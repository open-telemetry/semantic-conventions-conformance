# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Declaring a registry as a git URL rather than as a path on disk."""

from __future__ import annotations

import json
import subprocess
from collections.abc import Callable
from hashlib import sha256
from pathlib import Path

import pytest

from opentelemetry.conformance import Domain, _model, _registry
from opentelemetry.conformance._registry import (
    local_registry,
    parse_git_registry,
    provision,
)

_URL = "https://github.com/open-telemetry/semantic-conventions-genai.git"
_REPO = "open-telemetry/semantic-conventions-genai"


@pytest.fixture(autouse=True)
def process_checkouts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Callable[[], Path]:
    """Process-scoped directory for mutable git URL checkouts.

    Calling the returned function simulates starting a fresh process.
    """
    directories: list[Path] = []

    def start() -> Path:
        directory = tmp_path / f"process-{len(directories)}"
        directory.mkdir()
        directories.append(directory)
        return directory

    start()
    monkeypatch.setattr(_registry, "_process_checkouts", lambda: directories[-1])
    return start


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (f"{_URL}@67dff024[model]", (_URL, "67dff024", "model")),
        (f"{_URL}@release.git", (_URL, "release.git", None)),
        (f"{_URL}@main", (_URL, "main", None)),
        (f"{_URL}[model]", (_URL, None, "model")),
        (_URL, (_URL, None, None)),
    ],
)
def test_a_git_url_is_read_as_url_ref_and_sub_folder(
    value: str, expected: tuple[str, str | None, str | None]
) -> None:
    declared = parse_git_registry(value)

    assert declared is not None
    assert (declared.url, declared.ref, declared.sub_folder) == expected


@pytest.mark.parametrize(
    "value",
    [
        "/checkout/model",
        "../model",
        "${ROOT}/model",
        "https://example.com/registry.zip[model]",
        # A checkout that happens to be named like a URL's tail.
        "../semantic-conventions-genai.git",
    ],
)
def test_anything_that_is_not_a_git_url_stays_a_path(value: str) -> None:
    assert parse_git_registry(value) is None
    assert local_registry(value) == Path(value)


def test_a_git_url_is_fetched_once_into_the_cache(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setenv("SEMCONV_CACHE", str(tmp_path / "cache"))
    fetched: list[str] = []

    def extract(url: str, target: Path, *, label: str) -> None:
        del label
        fetched.append(url)
        (target / "model").mkdir(parents=True)

    monkeypatch.setattr(_registry, "_download_and_extract", extract)

    registry = local_registry(f"{_URL}@67dff024[model]")
    repo = "open-telemetry/semantic-conventions-genai"
    ref = "67dff024"
    key = sha256(f"{repo}\0{ref}".encode()).hexdigest()

    assert registry == tmp_path / "cache" / key / "model"
    assert registry.is_dir()
    assert local_registry(f"{_URL}@67dff024[model]") == registry
    assert fetched == [
        "https://github.com/open-telemetry/semantic-conventions-genai"
        "/archive/67dff024.tar.gz"
    ]


def test_a_ref_stays_one_directory_in_the_cache(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("SEMCONV_CACHE", str(tmp_path / "cache"))

    def extract(url: str, target: Path, *, label: str) -> None:
        del url, label
        target.mkdir(parents=True)

    monkeypatch.setattr(_registry, "_download_and_extract", extract)

    registry = local_registry(f"{_URL}@refs/tags/release/v1.0.0")

    assert registry.parent == tmp_path / "cache"


def test_a_traversal_ref_stays_one_directory_outside_the_cache(
    tmp_path, monkeypatch
) -> None:
    cache = tmp_path / "cache"
    monkeypatch.setenv("SEMCONV_CACHE", str(cache))

    def extract(url: str, target: Path, *, label: str) -> None:
        del url, label
        target.mkdir(parents=True)

    monkeypatch.setattr(_registry, "_download_and_extract", extract)

    registry = local_registry(f"{_URL}@release/../../v1.0")

    assert registry.parent != cache
    assert registry.parent.name == "process-0"
    assert not cache.exists()


def test_two_orgs_with_the_same_registry_name_do_not_share_a_checkout(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setenv("SEMCONV_CACHE", str(tmp_path / "cache"))

    def extract(url: str, target: Path, *, label: str) -> None:
        del url, label
        target.mkdir(parents=True)

    monkeypatch.setattr(_registry, "_download_and_extract", extract)

    theirs = local_registry("https://github.com/org-a/model.git@main")
    ours = local_registry("https://github.com/org-b/model.git@main")

    assert theirs != ours


def test_distinct_refs_do_not_share_a_checkout(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("SEMCONV_CACHE", str(tmp_path / "cache"))

    def extract(url: str, target: Path, *, label: str) -> None:
        del url, label
        target.mkdir(parents=True)

    monkeypatch.setattr(_registry, "_download_and_extract", extract)

    slash = local_registry(f"{_URL}@release/v1")
    dash = local_registry(f"{_URL}@release-v1")

    assert slash != dash


def test_a_url_that_is_not_on_github_says_so(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("SEMCONV_CACHE", str(tmp_path / "cache"))

    with pytest.raises(RuntimeError, match="only github.com"):
        local_registry("https://gitlab.com/org/registry.git@main[model]")


@pytest.mark.parametrize(
    ("ref", "expected_suffix"),
    [
        ("67dff024", "/archive/67dff024.tar.gz"),
        ("A" * 40, f"/archive/{'A' * 40}.tar.gz"),
        ("b0f9a325d386ea015f91477c3262219721273489", "/archive/b0f9a325d386ea015f91477c3262219721273489.tar.gz"),
        ("v1.46.0", "/archive/refs/tags/v1.46.0.tar.gz"),
        ("1.46.0", "/archive/refs/tags/1.46.0.tar.gz"),
        ("v1.46.0-alpha.1", "/archive/refs/tags/v1.46.0-alpha.1.tar.gz"),
        ("refs/tags/v1.46.0", "/archive/refs/tags/v1.46.0.tar.gz"),
        ("refs/tags/genai/v0.1.0", "/archive/refs/tags/genai/v0.1.0.tar.gz"),
        ("refs/tags/release#1", "/archive/refs/tags/release%231.tar.gz"),
        ("refs/tags/release%20x", "/archive/refs/tags/release%2520x.tar.gz"),
    ],
)
def test_provision_accepts_immutable_refs(
    tmp_path, monkeypatch, ref: str, expected_suffix: str
) -> None:
    cache = tmp_path / "cache"
    monkeypatch.setenv("SEMCONV_CACHE", str(cache))
    fetched: list[str] = []

    def extract(url: str, target: Path, *, label: str) -> None:
        del label
        fetched.append(url)
        target.mkdir(parents=True)

    monkeypatch.setattr(_registry, "_download_and_extract", extract)

    checkout = provision(_REPO, ref)

    assert checkout.parent == cache
    assert fetched == [f"https://github.com/{_REPO}{expected_suffix}"]


@pytest.mark.parametrize(
    "ref",
    [
        "main",
        "HEAD",
        "release/v1",
        "refs/heads/main",
        "refs/tags/",
        "refs/tags/a/../b",
        "refs/tags/v1.lock",
        "refs/tags/release/.hidden",
        "refs/tags/release.lock/v1",
        "refs/tags/release./v1",
        "",
        "deadbe",
        "v1.0",
        "v1.2.3.lock",
        "v1.2.3-a..b",
    ],
)
def test_provision_rejects_mutable_or_invalid_refs_even_when_cached(
    tmp_path, monkeypatch, ref: str
) -> None:
    cache = tmp_path / "cache"
    monkeypatch.setenv("SEMCONV_CACHE", str(cache))
    key = sha256(f"{_REPO}\0{ref}".encode()).hexdigest()
    stamped = cache / key
    stamped.mkdir(parents=True)
    (stamped / ".provisioned").touch()

    def unexpected_fetch(url: str, target: Path, *, label: str) -> None:
        del url, target, label
        raise AssertionError("mutable ref should not be fetched")

    monkeypatch.setattr(_registry, "_download_and_extract", unexpected_fetch)

    with pytest.raises(RuntimeError, match="not an immutable pin"):
        provision(_REPO, ref)


@pytest.mark.parametrize("suffix", ["@main", ""])
def test_mutable_git_url_is_process_scoped_and_skips_cache(
    tmp_path, monkeypatch, process_checkouts, suffix: str
) -> None:
    cache = tmp_path / "cache"
    monkeypatch.setenv("SEMCONV_CACHE", str(cache))
    fetched: list[str] = []

    def extract(url: str, target: Path, *, label: str) -> None:
        del label
        fetched.append(url)
        target.mkdir(parents=True)

    monkeypatch.setattr(_registry, "_download_and_extract", extract)

    url = f"{_URL}{suffix}"
    first = local_registry(url)
    second = local_registry(url)
    assert first == second
    assert first.parent.name == "process-0"
    assert not cache.exists()
    assert len(fetched) == 1

    process_checkouts()
    third = local_registry(url)
    assert third.parent.name == "process-1"
    assert third != first
    assert len(fetched) == 2


def test_domain_checkout_rejects_mutable_ref(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("SEMCONV_CACHE", str(tmp_path / "cache"))
    domain = Domain(
        name="demo",
        repo=_REPO,
        ref="main",
        classifier=lambda model: lambda span: (),
    )

    with pytest.raises(RuntimeError, match="not an immutable pin"):
        _ = domain.checkout


def test_provision_refetches_legacy_stamp_for_tag_pin(
    tmp_path, monkeypatch
) -> None:
    cache = tmp_path / "cache"
    monkeypatch.setenv("SEMCONV_CACHE", str(cache))
    ref = "v1.46.0"
    key = sha256(f"{_REPO}\0{ref}".encode()).hexdigest()
    legacy = cache / key
    legacy.mkdir(parents=True)
    # Old code left an empty .provisioned stamp from the ambiguous archive URL.
    (legacy / ".provisioned").touch()
    fetched: list[str] = []

    def extract(url: str, target: Path, *, label: str) -> None:
        del label
        fetched.append(url)
        target.mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr(_registry, "_download_and_extract", extract)

    expected = f"https://github.com/{_REPO}/archive/refs/tags/v1.46.0.tar.gz"
    checkout = provision(_REPO, ref)
    assert checkout == legacy
    assert fetched == [expected]
    assert (legacy / ".provisioned").read_text(encoding="utf-8") == (
        f"{expected}\n"
    )
    # Subsequent call hits the stamped tag-only checkout without re-fetching.
    provision(_REPO, ref)
    assert fetched == [expected]


def test_legacy_pinned_coverage_model_is_not_reused(
    tmp_path, monkeypatch
) -> None:
    cache = tmp_path / "cache"
    monkeypatch.setenv("SEMCONV_CACHE", str(cache))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        _model, "_process_models", lambda: tmp_path / "process-models"
    )
    ref = "v1.46.0"
    pin = f"semantic-conventions-genai-{ref}-model"
    # Pre-bump coverage-model fingerprint on main before tag-only-pins-v1.
    legacy_fingerprint = "f7bd190b8c91"
    legacy_dir = cache / "coverage-models" / "pinned"
    legacy_dir.mkdir(parents=True)
    legacy_model = legacy_dir / f"{pin}-{legacy_fingerprint}.json"
    legacy_model.write_text('{"spans": {"stale": {}}}', encoding="utf-8")

    checkout = tmp_path / "checkout"
    checkout.mkdir()
    weaver_calls: list[list[str]] = []

    def fake_run(
        command: list[str], **_kwargs: object
    ) -> subprocess.CompletedProcess[str]:
        weaver_calls.append(command)
        (Path(command[-1]) / "coverage-model.json").write_text(
            '{"spans": {"fresh": {}}}', encoding="utf-8"
        )
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(_model, "check_weaver", lambda: None)
    monkeypatch.setattr(_model.subprocess, "run", fake_run)

    resolved = _model.coverage_model_for(checkout, pin=pin)
    assert resolved.name != legacy_model.name
    assert len(weaver_calls) == 1
    assert json.loads(resolved.read_text(encoding="utf-8")) == {
        "spans": {"fresh": {}}
    }
