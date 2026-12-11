# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Build and directly run the Rust scenario in the current directory."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence, cast

MANIFEST = "Cargo.toml"
RUN = "run"
BUILD_RECORD = Path("target", "otel-conformance-executable")
CREATION_FLAGS = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0

CARGO_MISSING = "cargo was not found"
BINARY_MISSING = (
    "scenario binary was not found; run "
    "`otel-conformance-rust build` first"
)


class LayoutError(RuntimeError):
    """The Rust package or workspace could not be found."""


@dataclass(frozen=True)
class CargoPackage:
    """The manifest and selected binary target for a scenario package."""

    manifest: Path
    binary_name: str


def package_manifest(start: Path | None = None) -> Path:
    """Find the nearest Cargo package manifest at or above ``start``."""
    here = (start or Path.cwd()).resolve()
    for candidate in (here, *here.parents):
        manifest = candidate / MANIFEST
        if manifest.is_file():
            return manifest
    raise LayoutError(
        f"no package {MANIFEST} at or above {here} — "
        "`otel-conformance-rust` runs from inside a Cargo package"
    )


def cargo_package(manifest: Path) -> CargoPackage:
    """Return Cargo's resolved layout for the scenario package."""
    result = subprocess.run(
        [
            "cargo",
            "metadata",
            "--format-version",
            "1",
            "--no-deps",
            "--locked",
            "--manifest-path",
            str(manifest),
        ],
        check=False,
        capture_output=True,
        encoding="utf-8",
        creationflags=CREATION_FLAGS,
    )
    output = "\n".join(
        stream.strip()
        for stream in (result.stderr, result.stdout)
        if stream and stream.strip()
    )
    if result.returncode:
        detail = output or f"exit code {result.returncode}"
        raise LayoutError(f"cargo metadata failed for {manifest}: {detail}")
    try:
        metadata = cast(dict[str, object], json.loads(result.stdout))
    except json.JSONDecodeError as error:
        detail = output or "no output"
        raise LayoutError(
            f"cargo metadata returned invalid JSON for {manifest}: {detail}"
        ) from error

    package_values = metadata.get("packages")
    if not isinstance(package_values, list):
        raise LayoutError(
            f"cargo metadata for {manifest} has an invalid package layout"
        )

    package: dict[str, object] | None = None
    resolved_manifest = manifest.resolve()
    for value in cast(list[object], package_values):
        if not isinstance(value, dict):
            continue
        candidate = cast(dict[str, object], value)
        candidate_manifest = candidate.get("manifest_path")
        if (
            isinstance(candidate_manifest, str)
            and Path(candidate_manifest).resolve() == resolved_manifest
        ):
            package = candidate
            break
    if package is None:
        raise LayoutError(f"{manifest} is not a Cargo package manifest")

    target_values = package.get("targets")
    if not isinstance(target_values, list):
        raise LayoutError(f"cargo metadata for {manifest} has no targets")
    binaries: list[str] = []
    for value in cast(list[object], target_values):
        if not isinstance(value, dict):
            continue
        cargo_target = cast(dict[str, object], value)
        name = cargo_target.get("name")
        kinds = cargo_target.get("kind")
        if (
            isinstance(name, str)
            and isinstance(kinds, list)
            and "bin" in kinds
        ):
            binaries.append(name)

    default_run = package.get("default_run")
    if isinstance(default_run, str):
        if default_run not in binaries:
            raise LayoutError(
                f"cargo metadata for {manifest} has an invalid default-run "
                f"target {default_run!r}"
            )
        binary_name = default_run
    elif len(binaries) == 1:
        binary_name = binaries[0]
    elif not binaries:
        raise LayoutError(f"{manifest} has no binary target")
    else:
        raise LayoutError(
            f"{manifest} has multiple binary targets and no default-run"
        )

    return CargoPackage(
        manifest=resolved_manifest,
        binary_name=binary_name,
    )


def _cargo_messages(output: bytes) -> list[dict[str, object]]:
    messages: list[dict[str, object]] = []
    for line in output.splitlines(keepends=True):
        try:
            message = cast(object, json.loads(line))
        except (json.JSONDecodeError, UnicodeDecodeError):
            # Tools invoked by Cargo can write plain text to stdout.
            sys.stdout.buffer.write(line)
            continue
        if isinstance(message, dict):
            messages.append(cast(dict[str, object], message))
    return messages


def _built_executable(
    package: CargoPackage, messages: list[dict[str, object]]
) -> Path:
    executables: set[Path] = set()
    for artifact in messages:
        if artifact.get("reason") != "compiler-artifact":
            continue
        target = artifact.get("target")
        if not isinstance(target, dict):
            continue
        target = cast(dict[str, object], target)
        if (
            target.get("name") != package.binary_name
            or target.get("kind") != ["bin"]
        ):
            continue
        manifest_path = artifact.get("manifest_path")
        executable = artifact.get("executable")
        if (
            isinstance(manifest_path, str)
            and Path(manifest_path).resolve() == package.manifest
            and isinstance(executable, str)
        ):
            executables.add(Path(executable))

    if not executables:
        raise LayoutError(
            f"Cargo did not report an executable for {package.binary_name!r}"
        )
    if len(executables) > 1:
        raise LayoutError(
            f"Cargo reported multiple executables for {package.binary_name!r}; "
            "configure a single build target"
        )
    (path,) = executables
    if not path.is_absolute() or not path.is_file():
        raise LayoutError(f"Cargo reported an invalid executable path: {path}")
    return path


def build_command(package: CargoPackage) -> list[str]:
    """Build only the scenario package, in release mode."""
    return [
        "cargo",
        "build",
        "--release",
        "--locked",
        "--message-format=json-render-diagnostics",
        "--manifest-path",
        str(package.manifest),
        "--bin",
        package.binary_name,
    ]


def build(manifest: Path) -> int:
    """Build the scenario and record its executable for future runs."""
    package = cargo_package(manifest)
    result = subprocess.run(
        build_command(package),
        check=False,
        stdin=0,
        stdout=subprocess.PIPE,
        stderr=2,
        creationflags=CREATION_FLAGS,
    )
    messages = _cargo_messages(result.stdout)
    if result.returncode:
        return result.returncode

    executable = _built_executable(package, messages)
    record = manifest.parent / BUILD_RECORD
    try:
        record.parent.mkdir(parents=True, exist_ok=True)
        record.write_text(str(executable), encoding="utf-8")
    except (OSError, UnicodeError) as error:
        raise LayoutError(
            f"could not write build record {record}: {error}"
        ) from error
    return 0


def run_command(manifest: Path, arguments: Sequence[str] = ()) -> list[str]:
    """Read the path recorded by the last successful build without Cargo."""
    record = manifest.parent / BUILD_RECORD
    try:
        executable = Path(record.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise LayoutError(BINARY_MISSING) from error
    except (OSError, UnicodeError) as error:
        raise LayoutError(
            f"could not read build record {record}: {error}"
        ) from error
    if not executable.is_absolute() or "\0" in str(executable):
        raise LayoutError(f"invalid executable path in build record {record}")
    return [str(executable), *arguments]


def _call(command: list[str]) -> int:
    # A Windows process without a console needs the runner's pipes explicitly.
    return subprocess.call(  # noqa: S603
        command, stdin=0, stdout=1, stderr=2, creationflags=CREATION_FLAGS
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="otel-conformance-rust",
        description=__doc__,
    )
    subcommands = parser.add_subparsers(dest="command", required=True)
    subcommands.add_parser("build", help="compile this scenario in release mode")
    subcommands.add_parser(
        RUN,
        help="run the compiled scenario; pass it all following arguments",
    )

    words = list(sys.argv[1:] if argv is None else argv)
    scenario_arguments: list[str] = []
    if words and words[0] == RUN:
        words, scenario_arguments = words[:1], words[1:]
    arguments = parser.parse_args(words)
    try:
        manifest = package_manifest()
        if arguments.command == RUN:
            command = run_command(manifest, scenario_arguments)
            try:
                return _call(command)
            except FileNotFoundError:
                return _fail(parser, BINARY_MISSING)
        try:
            return build(manifest)
        except FileNotFoundError:
            return _fail(parser, CARGO_MISSING)
    except LayoutError as error:
        return _fail(parser, str(error))


def _fail(parser: argparse.ArgumentParser, message: str) -> int:
    print(f"{parser.prog}: error: {message}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
