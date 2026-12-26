# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Fetching a pinned semantic-convention registry.

A registry is a GitHub checkout at a pinned ref, not something a package can
commit, so it is fetched into a cache and reused. Which repo and which ref are
the caller's — this module only knows how to put one on disk.
"""

from __future__ import annotations

import atexit
import logging
import os
import re
import shutil
import subprocess
import tarfile
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from functools import cache
from hashlib import sha256
from pathlib import Path

logger = logging.getLogger(__name__)

# Bounds the fetch so a slow or unreachable GitHub doesn't hang a run until
# the OS-level socket timeout.
_FETCH_TIMEOUT_SECONDS = 60
_VERSION_TIMEOUT_SECONDS = 10

_GITHUB = "https://github.com/"

_COMMIT_SHA = re.compile(r"^[0-9a-fA-F]{7,40}$")
_SHA_ARCHIVE_URL = re.compile(
    r"^https://github\.com/([^/]+/[^/]+)/archive/([0-9a-fA-F]{7,40})\.tar\.gz$"
)
_CODELOAD_COMMIT_URL = re.compile(
    r"^https://codeload\.github\.com/([^/]+/[^/]+)/tar\.gz/([0-9a-fA-F]{40})$"
)
_VERSION_TAG = re.compile(
    r"^v?\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$"
)
_INVALID_TAG_CHARS = re.compile(r"[\x00-\x1f\x7f ~^:?*\[\\]")

# Weaver's registry-as-git-URL syntax: <url>.git, optionally @<ref>, optionally
# [<sub folder>]. See the --registry argument of any weaver command. The scheme
# is what tells it apart from a local checkout named `<something>.git`.
_GIT_REGISTRY = re.compile(
    r"^(?P<url>[a-zA-Z][a-zA-Z0-9+.-]*://[^\s\[\]]+?\.git)"
    r"(?:@(?P<ref>[^\s\[\]]+))?"
    r"(?:\[(?P<sub_folder>[^\]]+)\])?$"
)


def load_version_pins(path: Path) -> dict[str, str]:
    """Read a ``versions.env`` file into a mapping."""
    pins: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        key, separator, value = line.partition("=")
        if not separator:
            raise RuntimeError(f"Invalid version pin in {path}: {raw_line!r}")
        pins[key.strip()] = value.strip().strip('"').strip("'")
    return pins


def require_pin(path: Path, name: str) -> str:
    """Read one pin, saying where to fix it when it isn't there."""
    pins = load_version_pins(path)
    try:
        return pins[name]
    except KeyError:
        raise RuntimeError(f"{path} is missing the pin {name}") from None


@dataclass(frozen=True)
class GitRegistry:
    """A registry declared as a git URL rather than as a path on disk."""

    url: str
    ref: str | None = None
    sub_folder: str | None = None

    @property
    def repo(self) -> str:
        """The ``org/name`` to fetch an archive of."""
        if not self.url.startswith(_GITHUB):
            raise RuntimeError(
                f"{self.url}: a registry URL is fetched as a GitHub archive, "
                "so only github.com URLs work here"
            )
        return self.url[len(_GITHUB) :].removesuffix(".git")


def parse_git_registry(value: str) -> GitRegistry | None:
    """Read ``<url>.git@<ref>[<sub folder>]``; None if it isn't one."""
    match = _GIT_REGISTRY.match(value.strip())
    if match is None:
        return None
    return GitRegistry(**match.groupdict())


def _valid_tag_name(name: str) -> bool:
    """Whether ``name`` is a safe, well-formed git tag name."""
    if not name or name.startswith(("/", ".")) or name.endswith(("/", ".")):
        return False
    if "//" in name or ".." in name or "@{" in name:
        return False
    if _INVALID_TAG_CHARS.search(name) is not None:
        return False
    for part in name.split("/"):
        if (
            not part
            or part.startswith(".")
            or part.endswith(".")
            or part.endswith(".lock")
        ):
            return False
    return True


def _pinned_archive_url(repo: str, ref: str) -> str | None:
    """Return the GitHub archive URL for an immutable ``ref``, else None.

    Accepts a 7-40 hex commit SHA, a semver-like version tag (e.g. ``v1.46.0``),
    or an explicit ``refs/tags/<tag>`` ref. Tags use ``/archive/refs/tags/``
    so GitHub refuses a branch that happens to share the same name.
    """
    if _COMMIT_SHA.fullmatch(ref):
        return f"https://github.com/{repo}/archive/{ref}.tar.gz"
    if _VERSION_TAG.fullmatch(ref) and _valid_tag_name(ref):
        encoded = urllib.parse.quote(ref, safe="/")
        return f"https://github.com/{repo}/archive/refs/tags/{encoded}.tar.gz"
    if ref.startswith("refs/tags/"):
        tag = ref.removeprefix("refs/tags/")
        if _valid_tag_name(tag):
            encoded = urllib.parse.quote(tag, safe="/")
            return (
                f"https://github.com/{repo}/archive/refs/tags/{encoded}.tar.gz"
            )
    return None


@cache
def _process_checkouts() -> Path:
    """Temporary directory for unpinned git URL checkouts in this process."""
    directory = Path(tempfile.mkdtemp(prefix="otel-conformance-checkouts-"))
    atexit.register(shutil.rmtree, directory, ignore_errors=True)
    return directory


def _fetch_cached(repo: str, ref: str, *, url: str, root: Path) -> Path:
    """Fetch ``url`` into ``root/<sha256(repo\\0ref)>`` once per ``root``.

    Write the archive URL into ``.provisioned`` so legacy empty stamps from
    the old ambiguous ``/archive/{ref}.tar.gz`` URL are re-fetched rather than
    trusted as immutable pins.
    """
    label = repo.rpartition("/")[2]
    key = sha256(f"{repo}\0{ref}".encode()).hexdigest()
    target = root / key
    stamp = target / ".provisioned"
    if stamp.is_file() and stamp.read_text(encoding="utf-8") == f"{url}\n":
        return target

    _download_and_extract(url, target, label=label)
    stamp.write_text(f"{url}\n", encoding="utf-8")
    return target


def local_registry(value: str) -> Path:
    """A declared registry as a directory, fetching it when it is a git URL.

    Weaver takes a URL itself, but a domain's advice data is built by reading
    files out of the registry, which no weaver command hands back. Pinned refs
    go into ``$SEMCONV_CACHE`` via :func:`provision`; mutable refs (branches
    or an omitted ref) are fetched into a process-scoped temporary checkout so
    later runs pick up upstream changes instead of reading a stale cache.
    """
    declared = parse_git_registry(value)
    if declared is None:
        return Path(value)
    repo = declared.repo
    # No ref is the default branch, which is what GitHub serves for HEAD.
    ref = declared.ref or "HEAD"
    if _pinned_archive_url(repo, ref) is not None:
        checkout = provision(repo, ref)
    else:
        url = f"https://github.com/{repo}/archive/{ref}.tar.gz"
        checkout = _fetch_cached(
            repo, ref, url=url, root=_process_checkouts()
        )
    return checkout / declared.sub_folder if declared.sub_folder else checkout


def cache_dir() -> Path:
    """Where fetched registries live. ``SEMCONV_CACHE`` overrides it."""
    override = os.environ.get("SEMCONV_CACHE")
    if override:
        return Path(override)
    return Path.home() / ".cache" / "otel-conformance" / "semconv"


def provision(repo: str, ref: str) -> Path:
    """Fetch ``github.com/<repo>`` at an immutable ``ref`` into the cache.

    Accepts a commit SHA, a version tag, or ``refs/tags/<tag>``. Mutable refs
    such as branches are rejected before consulting the cache stamp so a
    cached checkout cannot silently go stale.
    """
    url = _pinned_archive_url(repo, ref)
    if url is None:
        raise RuntimeError(
            f"{ref!r} is not an immutable pin for {repo}; use a commit SHA, "
            "a version tag (e.g. v1.46.0), or refs/tags/<tag>"
        )
    return _fetch_cached(repo, ref, url=url, root=cache_dir())


def _verify_commit_resolution(
    url: str,
    response_url: str,
    *,
    label: str,
    pax_headers: dict[str, str] | None = None,
) -> None:
    """Ensure a SHA archive URL actually resolved to a matching commit."""
    expected = _SHA_ARCHIVE_URL.fullmatch(url)
    if expected is None:
        return
    expected_repo, expected_sha = expected.groups()
    resolved = _CODELOAD_COMMIT_URL.fullmatch(response_url)
    if resolved is None:
        raise RuntimeError(
            f"{expected_sha!r} did not resolve to a commit for {label}: "
            f"{url} redirected to {response_url}"
        )
    resolved_repo, resolved_sha = resolved.groups()
    if resolved_repo.lower() != expected_repo.lower() or not (
        resolved_sha.lower().startswith(expected_sha.lower())
    ):
        raise RuntimeError(
            f"{expected_sha!r} did not match resolved commit "
            f"{resolved_sha!r} for {label}"
        )
    if pax_headers is not None:
        comment = pax_headers.get("comment")
        if comment is not None and comment.lower() != resolved_sha.lower():
            raise RuntimeError(
                f"Archive commit {comment!r} did not match resolved commit "
                f"{resolved_sha!r} for {label}"
            )


def _download_and_extract(url: str, target: Path, *, label: str) -> None:
    """Download a ``.tar.gz`` and move its single top-level directory to ``target``."""
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(
        dir=str(target.parent), prefix=f"{label}-"
    ) as tmp:
        archive = Path(tmp) / "src.tar.gz"
        extracted = Path(tmp) / "extract"
        extracted.mkdir()

        logger.info("Fetching %s from %s", label, url)
        try:
            with (
                urllib.request.urlopen(  # noqa: S310
                    url, timeout=_FETCH_TIMEOUT_SECONDS
                ) as response,
                archive.open("wb") as out,
            ):
                response_url = response.url
                _verify_commit_resolution(url, response_url, label=label)
                shutil.copyfileobj(response, out)
        except (TimeoutError, urllib.error.URLError) as error:
            raise RuntimeError(
                f"Failed to fetch {label} from {url}: {error}"
            ) from error
        with tarfile.open(archive, "r:gz") as tar:
            _verify_commit_resolution(
                url, response_url, label=label, pax_headers=tar.pax_headers
            )
            tar.extractall(extracted, filter="data")

        roots = [entry for entry in extracted.iterdir() if entry.is_dir()]
        if len(roots) != 1:
            raise RuntimeError(
                f"Unexpected layout in the {label} archive: "
                f"{[entry.name for entry in roots]}"
            )
        if target.exists():
            shutil.rmtree(target)
        shutil.move(str(roots[0]), str(target))


_PINS = Path(__file__).parent / "versions.env"


def weaver_version() -> str:
    """The weaver release this repo pins."""
    return require_pin(_PINS, "WEAVER_VERSION")


class WeaverNotInstalledError(RuntimeError):
    """No ``weaver`` on PATH, so nothing can be checked."""


@cache
def check_weaver(*, required: bool = True) -> None:
    """Refuse a run with no weaver; warn when it isn't the pinned version.

    A different version still works and is often what a maintainer wants, so
    that only warns — but the advice weaver gives is part of what a run
    records, and a mismatch explains a data file that moved for no other
    visible reason. Cached, so the warning is said once however many sessions
    a process opens.
    """
    installed = _installed_weaver_version()
    if installed is None:
        if not required:
            return
        raise WeaverNotInstalledError(
            "weaver is not on PATH — install the version pinned in "
            f"{_PINS.name} ({weaver_version()}) from "
            "https://github.com/open-telemetry/weaver/releases"
        )
    pinned = weaver_version()
    if installed != pinned.lstrip("v"):
        logger.warning(
            "weaver %s is on PATH, but the pin is %s — findings and coverage "
            "may differ from what CI records",
            installed,
            pinned,
        )


def _installed_weaver_version() -> str | None:
    """``weaver --version`` as a bare version, or None if it can't be read."""
    weaver = shutil.which("weaver")
    if weaver is None:
        return None
    try:
        completed = subprocess.run(  # noqa: S603
            [weaver, "--version"],
            capture_output=True,
            text=True,
            timeout=_VERSION_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if completed.returncode != 0:
        return None
    # "weaver 0.25.1"; a pin is written as a release tag, "v0.25.1".
    words = completed.stdout.split()
    return words[-1].lstrip("v") if words else None
