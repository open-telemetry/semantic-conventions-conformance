# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Tests for locating, building, and launching Rust scenarios."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

import otel_conformance_rust
from otel_conformance_rust import (
    BUILD_RECORD,
    MANIFEST,
    CargoPackage,
    LayoutError,
    build_command,
    cargo_package,
    package_manifest,
)


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / MANIFEST).write_text(
        '[workspace]\nmembers = ["server"]\n',
        encoding="utf-8",
    )
    package = tmp_path / "server"
    package.mkdir()
    (package / MANIFEST).write_text(
        '[package]\nname = "rust-server"\nversion = "0.1.0"\n',
        encoding="utf-8",
    )
    return tmp_path


@pytest.fixture
def package(root: Path) -> CargoPackage:
    return CargoPackage(
        manifest=(root / "server" / MANIFEST).resolve(),
        binary_name="rust-server",
    )


@pytest.fixture
def build_record(package: CargoPackage) -> Path:
    record = package.manifest.parent / BUILD_RECORD
    record.parent.mkdir()
    record.write_text(
        str(package.manifest.parent / package.binary_name), encoding="utf-8"
    )
    return record


def metadata(
    package: CargoPackage,
    *,
    binaries: tuple[str, ...] | None = None,
    default_run: str | None = None,
) -> dict[str, object]:
    names = binaries or (package.binary_name,)
    return {
        "workspace_root": str(package.manifest.parent.parent),
        "target_directory": str(package.manifest.parent.parent / "custom-target"),
        "packages": [
            {
                "manifest_path": str(package.manifest),
                "default_run": default_run,
                "targets": [
                    {"name": name, "kind": ["bin"]} for name in names
                ],
            }
        ],
    }


def artifact(package: CargoPackage, executable: Path) -> dict[str, object]:
    return {
        "reason": "compiler-artifact",
        "manifest_path": str(package.manifest),
        "target": {"name": package.binary_name, "kind": ["bin"]},
        "executable": str(executable),
        "fresh": True,
    }


class TestFindingThePackage:
    def test_the_package_is_the_nearest_manifest(self, root: Path) -> None:
        scenario = root / "server" / "scenario"
        scenario.mkdir()

        assert package_manifest(scenario) == root / "server" / MANIFEST

    def test_being_outside_a_package_says_so(self, tmp_path: Path) -> None:
        with pytest.raises(LayoutError, match="package"):
            package_manifest(tmp_path)


class TestBuilding:
    def test_it_builds_the_current_package_in_release_mode(
        self, package: CargoPackage
    ) -> None:
        command = build_command(package)

        assert "--release" in command
        assert "--locked" in command
        assert command[command.index("--manifest-path") + 1] == str(
            package.manifest
        )
        assert command[command.index("--bin") + 1] == package.binary_name

    @pytest.mark.parametrize(
        ("count", "error"),
        [
            (0, "Cargo did not report an executable"),
            (2, "Cargo reported multiple executables"),
        ],
    )
    def test_build_requires_a_unique_executable(
        self,
        package: CargoPackage,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        count: int,
        error: str,
    ) -> None:
        output = "\n".join(
            json.dumps(artifact(package, package.manifest.parent / str(index)))
            for index in range(count)
        ).encode("utf-8")
        monkeypatch.chdir(package.manifest.parent)
        monkeypatch.setattr(
            otel_conformance_rust, "cargo_package", lambda _: package
        )
        monkeypatch.setattr(
            otel_conformance_rust.subprocess,
            "run",
            lambda command, **_: subprocess.CompletedProcess(command, 0, output),
        )

        assert otel_conformance_rust.main(["build"]) == 1
        assert error in capsys.readouterr().err
        assert not (package.manifest.parent / BUILD_RECORD).exists()

    def test_failed_build_forwards_plain_stdout_bytes(
        self,
        package: CargoPackage,
        monkeypatch: pytest.MonkeyPatch,
        capsysbinary: pytest.CaptureFixture[bytes],
    ) -> None:
        plain_output = b"build tool: \xe9\r\n"
        output = plain_output + b'{"reason":"build-finished","success":false}\r\n'
        monkeypatch.chdir(package.manifest.parent)
        monkeypatch.setattr(
            otel_conformance_rust, "cargo_package", lambda _: package
        )
        monkeypatch.setattr(
            otel_conformance_rust.subprocess,
            "run",
            lambda command, **_: subprocess.CompletedProcess(command, 101, output),
        )

        assert otel_conformance_rust.main(["build"]) == 101
        assert capsysbinary.readouterr().out == plain_output


class TestCommandLineErrors:
    def test_help_is_handled_by_the_launcher(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        with pytest.raises(SystemExit) as exit_info:
            otel_conformance_rust.main(["--help"])

        assert exit_info.value.code == 0
        assert "usage: otel-conformance-rust" in capsys.readouterr().out

    def test_only_run_accepts_unknown_arguments(self) -> None:
        with pytest.raises(SystemExit) as exit_info:
            otel_conformance_rust.main(["build", "--flag"])

        assert exit_info.value.code == 2

    def test_missing_package_is_reported(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        monkeypatch.chdir(tmp_path)

        assert otel_conformance_rust.main(["build"]) == 1
        assert "error: no package Cargo.toml" in capsys.readouterr().err

    def test_missing_cargo_is_reported_when_building(
        self,
        package: CargoPackage,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        def missing(
            command: list[str], **_: object
        ) -> subprocess.CompletedProcess[str]:
            raise FileNotFoundError(2, "No such file or directory")

        monkeypatch.chdir(package.manifest.parent)
        monkeypatch.setattr(
            otel_conformance_rust, "cargo_package", lambda _: package
        )
        monkeypatch.setattr(otel_conformance_rust.subprocess, "run", missing)

        assert otel_conformance_rust.main(["build"]) == 1
        assert (
            "otel-conformance-rust: error: cargo was not found"
            in capsys.readouterr().err
        )

    def test_missing_cargo_is_reported_before_building(
        self,
        package: CargoPackage,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        def missing(
            command: list[str], **_: object
        ) -> subprocess.CompletedProcess[str]:
            raise FileNotFoundError(2, "No such file or directory")

        monkeypatch.chdir(package.manifest.parent)
        monkeypatch.setattr(otel_conformance_rust.subprocess, "run", missing)

        assert otel_conformance_rust.main(["build"]) == 1
        assert (
            "otel-conformance-rust: error: cargo was not found"
            in capsys.readouterr().err
        )

    def test_missing_scenario_binary_suggests_building(
        self,
        package: CargoPackage,
        build_record: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        def missing(command: list[str], **_: object) -> int:
            raise FileNotFoundError(2, "No such file or directory")

        monkeypatch.chdir(package.manifest.parent)
        monkeypatch.setattr(otel_conformance_rust.subprocess, "call", missing)

        assert otel_conformance_rust.main(["run"]) == 1
        assert (
            "scenario binary was not found; run "
            "`otel-conformance-rust build` first" in capsys.readouterr().err
        )

    def test_run_without_build_suggests_building(
        self,
        package: CargoPackage,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        monkeypatch.chdir(package.manifest.parent)

        assert otel_conformance_rust.main(["run"]) == 1
        assert "`otel-conformance-rust build` first" in capsys.readouterr().err

    def test_invalid_record_does_not_run_a_relative_path(
        self,
        package: CargoPackage,
        build_record: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        monkeypatch.chdir(package.manifest.parent)
        build_record.write_text("relative-binary", encoding="utf-8")

        assert otel_conformance_rust.main(["run"]) == 1
        assert "invalid executable path" in capsys.readouterr().err


class TestRunning:
    def test_the_layout_comes_from_cargo(
        self, package: CargoPackage, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        commands: list[list[str]] = []

        def cargo_metadata(
            command: list[str], **_: object
        ) -> subprocess.CompletedProcess[str]:
            commands.append(command)
            return subprocess.CompletedProcess(
                command,
                0,
                stdout=json.dumps(metadata(package)),
            )

        monkeypatch.setattr(
            otel_conformance_rust.subprocess, "run", cargo_metadata
        )

        assert cargo_package(package.manifest) == package
        assert commands[0][0:2] == ["cargo", "metadata"]
        assert commands[0][commands[0].index("--manifest-path") + 1] == str(
            package.manifest
        )

    def test_cargo_metadata_preserves_utf8_manifest_paths(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        manifest = (tmp_path / "caf\u00e9" / MANIFEST).resolve()
        expected = CargoPackage(manifest, "rust-server")
        payload = json.dumps(metadata(expected), ensure_ascii=False).encode(
            "utf-8"
        )
        script = f"import sys; sys.stdout.buffer.write({payload!r})"
        run = subprocess.run

        def cargo_metadata(
            _command: list[str], *, encoding: str = "cp1252", **_: object
        ) -> subprocess.CompletedProcess[str]:
            return run(
                [sys.executable, "-c", script],
                check=True,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                encoding=encoding,
                creationflags=otel_conformance_rust.CREATION_FLAGS,
            )

        monkeypatch.setattr(otel_conformance_rust.subprocess, "run", cargo_metadata)

        assert cargo_package(manifest) == expected

    def test_the_binary_target_name_comes_from_cargo(
        self, package: CargoPackage, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        expected = CargoPackage(
            package.manifest,
            "scenario-server",
        )
        monkeypatch.setattr(
            otel_conformance_rust.subprocess,
            "run",
            lambda command, **_: subprocess.CompletedProcess(
                command,
                0,
                stdout=json.dumps(metadata(expected)),
            ),
        )

        assert cargo_package(package.manifest) == expected

    def test_default_run_selects_one_of_multiple_binaries(
        self, package: CargoPackage, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(
            otel_conformance_rust.subprocess,
            "run",
            lambda command, **_: subprocess.CompletedProcess(
                command,
                0,
                stdout=json.dumps(
                    metadata(
                        package,
                        binaries=("first", "scenario-server"),
                        default_run="scenario-server",
                    )
                ),
            ),
        )

        assert cargo_package(package.manifest).binary_name == "scenario-server"

    def test_multiple_binaries_without_default_run_are_rejected(
        self, package: CargoPackage, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(
            otel_conformance_rust.subprocess,
            "run",
            lambda command, **_: subprocess.CompletedProcess(
                command,
                0,
                stdout=json.dumps(
                    metadata(package, binaries=("first", "second"))
                ),
            ),
        )

        with pytest.raises(LayoutError, match="multiple binary targets"):
            cargo_package(package.manifest)

    def test_cargo_metadata_failure_is_a_layout_error(
        self, package: CargoPackage, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def cargo_metadata(
            command: list[str], **options: object
        ) -> subprocess.CompletedProcess[str]:
            assert options["check"] is False
            return subprocess.CompletedProcess(
                command,
                101,
                stdout="",
                stderr="invalid Cargo.lock",
            )

        monkeypatch.setattr(
            otel_conformance_rust.subprocess, "run", cargo_metadata
        )

        with pytest.raises(LayoutError, match="invalid Cargo.lock"):
            cargo_package(package.manifest)

    def test_non_json_cargo_metadata_is_a_layout_error(
        self, package: CargoPackage, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def cargo_metadata(
            command: list[str], **_: object
        ) -> subprocess.CompletedProcess[str]:
            return subprocess.CompletedProcess(
                command,
                0,
                stdout="not JSON",
                stderr="",
            )

        monkeypatch.setattr(
            otel_conformance_rust.subprocess, "run", cargo_metadata
        )

        with pytest.raises(LayoutError, match="not JSON"):
            cargo_package(package.manifest)

    @pytest.mark.parametrize(
        "arguments", [["--flag", "value"], ["--help"], ["--he"], ["-h"]]
    )
    def test_arguments_reach_the_scenario(
        self,
        package: CargoPackage,
        build_record: Path,
        monkeypatch: pytest.MonkeyPatch,
        arguments: list[str],
    ) -> None:
        commands: list[list[str]] = []
        monkeypatch.chdir(package.manifest.parent)
        monkeypatch.setattr(
            otel_conformance_rust.subprocess,
            "call",
            lambda command, **_: commands.append(command) or 0,
        )

        assert otel_conformance_rust.main(["run", *arguments]) == 0
        assert commands[0][1:] == arguments

    def test_running_executes_what_building_produced_without_cargo(
        self, package: CargoPackage, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        commands: list[list[str]] = []
        target = package.manifest.parent.parent / "custom-target"
        filename = f"{package.binary_name}{'.exe' if os.name == 'nt' else ''}"
        stale = target / "release" / filename
        stale.parent.mkdir(parents=True)
        stale.touch()
        executable = target / "host-triple" / "release" / filename
        executable.parent.mkdir(parents=True)
        executable.touch()
        monkeypatch.chdir(package.manifest.parent)

        def cargo(
            command: list[str], **options: object
        ) -> subprocess.CompletedProcess[str] | subprocess.CompletedProcess[bytes]:
            assert options["creationflags"] == (
                subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            )
            commands.append(command)
            if command[1] == "metadata":
                return subprocess.CompletedProcess(
                    command, 0, stdout=json.dumps(metadata(package))
                )
            assert command[1] == "build"
            assert "--message-format=json-render-diagnostics" in command
            other_package = CargoPackage(
                package.manifest.parent.parent / MANIFEST, package.binary_name
            )
            return subprocess.CompletedProcess(
                command,
                0,
                stdout="\n".join(
                    json.dumps(item)
                    for item in (
                        artifact(other_package, stale),
                        artifact(package, executable),
                    )
                ).encode("utf-8"),
            )

        def call(command: list[str], **options: object) -> int:
            assert options["creationflags"] == (
                subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            )
            commands.append(command)
            return 0

        monkeypatch.setattr(
            otel_conformance_rust.subprocess, "run", cargo
        )
        monkeypatch.setattr(otel_conformance_rust.subprocess, "call", call)
        assert otel_conformance_rust.main(["build"]) == 0

        def missing_cargo(command: list[str], **_: object) -> None:
            pytest.fail(f"run must not invoke Cargo: {command}")

        monkeypatch.setattr(
            otel_conformance_rust.subprocess, "run", missing_cargo
        )
        assert otel_conformance_rust.main(["run", "--flag"]) == 0
        assert [command[0] for command in commands] == [
            "cargo",
            "cargo",
            str(executable),
        ]
        assert commands[-1] == [str(executable), "--flag"]

    @pytest.mark.skipif(os.name != "nt", reason="Windows console-free pipes")
    def test_running_preserves_the_driver_stdin_and_stdout_on_windows(
        self, package: CargoPackage, build_record: Path
    ) -> None:
        build_record.write_text(sys.executable, encoding="utf-8")
        script = (
            "import os, sys, threading\n"
            "timeout = threading.Timer(5, os._exit, args=(1,))\n"
            "timeout.daemon = True\n"
            "timeout.start()\n"
            "sys.stdout.write(sys.stdin.read())"
        )
        completed = subprocess.run(
            [
                sys.executable,
                "-c",
                "from otel_conformance_rust import main; raise SystemExit(main())",
                "run",
                "-c",
                script,
            ],
            cwd=package.manifest.parent,
            env={
                **os.environ,
                "PYTHONPATH": str(
                    Path(otel_conformance_rust.__file__).resolve().parents[1]
                ),
            },
            input="driver input\n",
            capture_output=True,
            text=True,
            timeout=10,
            creationflags=subprocess.CREATE_NO_WINDOW,
            check=True,
        )
        assert completed.stdout == "driver input\n"
