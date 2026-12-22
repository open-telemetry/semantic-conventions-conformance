# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""The Java toolchain a scenario directory no longer has to restate."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

import otel_conformance_java
from otel_conformance_java import (
    AGENT_CONTROL_JAR,
    AGENT_JAR,
    BUILD_MARKER,
    JAVA_RUNTIME,
    SCENARIO_LAUNCHER,
    LayoutError,
    RuntimePreparationError,
    build_root,
    gradle_command,
    java_launch,
)

MAIN = "ArmeriaJavaagentServerScenario"
PROJECT = "armeria:opentelemetry-javaagent"
RUNTIME = "armeria-opentelemetry-javaagent"


def prepare_runtime(
    root: Path, project: str, version: int = 25, *, agent: bool = False
) -> Path:
    executable = root / f"jdk {version}" / "bin" / "java.exe"
    executable.parent.mkdir(parents=True, exist_ok=True)
    executable.touch()
    executable.chmod(0o755)
    runtime = root / "build" / "scenario-runtime" / project.replace(":", "-")
    runtime.mkdir(parents=True, exist_ok=True)
    (runtime / JAVA_RUNTIME).write_text(
        json.dumps(
            {
                "executable": str(executable),
                "languageVersion": version,
                "agentRequired": agent,
            }
        ),
        encoding="utf-8",
    )
    if agent:
        (runtime / "agent").mkdir(exist_ok=True)
        (runtime / "agent" / AGENT_JAR).touch()
        (runtime / "agent" / AGENT_CONTROL_JAR).touch()
    return executable


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / BUILD_MARKER).write_text("", encoding="utf-8")
    prepare_runtime(tmp_path, PROJECT, agent=True)
    return tmp_path


class TestFindingTheBuild:
    def test_it_is_found_from_a_scenario_directory(self, root: Path) -> None:
        """How deep a scenario sits is the layout's business, not its own."""
        scenario = root / "armeria" / "server" / "opentelemetry-javaagent"
        scenario.mkdir(parents=True)

        assert build_root(scenario) == root

    def test_the_build_root_itself_counts(self, root: Path) -> None:
        assert build_root(root) == root

    def test_being_outside_a_build_says_so(self, tmp_path: Path) -> None:
        with pytest.raises(LayoutError, match=BUILD_MARKER):
            build_root(tmp_path)


class TestPreparing:
    def test_it_runs_the_committed_wrapper(self, root: Path) -> None:
        command = gradle_command(root, f":{PROJECT}:prepareRuntime")

        wrapper = root / "gradle" / "wrapper" / "gradle-wrapper.jar"
        assert "org.gradle.wrapper.GradleWrapperMain" in command
        assert str(wrapper) in command
        assert command[-1] == f":{PROJECT}:prepareRuntime"

    def test_it_names_the_project_rather_than_relying_on_the_directory(
        self, root: Path
    ) -> None:
        """A scenario runs from its own directory, not the build's."""
        command = gradle_command(root, f":{PROJECT}:prepareRuntime")

        assert command[command.index("--project-dir") + 1] == str(root)


class TestRunning:
    def test_an_agent_run_attaches_the_agent(self, root: Path) -> None:
        command, _ = java_launch(root, PROJECT, MAIN)

        agent = (
            f"-javaagent:"
            f"{root / 'build' / 'scenario-runtime' / RUNTIME / 'agent'}"
        )
        assert any(argument.startswith(agent) for argument in command)
        extension = (
            root
            / "build"
            / "scenario-runtime"
            / RUNTIME
            / "agent"
            / AGENT_CONTROL_JAR
        )
        assert f"-Dotel.javaagent.extensions={extension}" in command
        assert "-Dotel.conformance.agent.control.required=true" in command

    def test_a_nested_project_gets_its_own_runtime(self, root: Path) -> None:
        """Two libraries can both have a project called `javaagent`."""
        prepare_runtime(root, "okhttp:javaagent")
        command, _ = java_launch(root, "okhttp:javaagent", MAIN)

        classpath = command[command.index("-classpath") + 1]
        assert classpath.startswith(
            str(root / "build" / "scenario-runtime" / "okhttp-javaagent")
        )

    def test_the_runtime_is_the_builds_rather_than_the_projects(
        self, root: Path
    ) -> None:
        """Where a Gradle project sits on disk is the build's business."""
        command, _ = java_launch(root, PROJECT, MAIN)

        classpath = command[command.index("-classpath") + 1]
        assert classpath.startswith(
            str(root / "build" / "scenario-runtime" / RUNTIME)
        )

    def test_a_run_without_the_agent_does_not_attach_it(
        self, root: Path
    ) -> None:
        prepare_runtime(root, PROJECT, agent=False)
        command, env = java_launch(root, PROJECT, MAIN)

        assert env is None
        assert not any(
            argument.startswith("-javaagent:") for argument in command
        )
        assert not any(
            argument.startswith("-Dotel.javaagent.extensions=")
            or argument == "-Dotel.conformance.agent.control.required=true"
            for argument in command
        )

    def test_it_runs_java_rather_than_gradle(self, root: Path) -> None:
        """A long-lived Gradle daemon would serve a stale OTLP endpoint."""
        command, _ = java_launch(root, PROJECT, MAIN)

        assert "org.gradle.wrapper.GradleWrapperMain" not in command
        assert command[-2:] == [SCENARIO_LAUNCHER, MAIN]

    def test_the_classpath_is_whatever_the_library_resolved(
        self, root: Path
    ) -> None:
        command, _ = java_launch(root, PROJECT, MAIN)

        classpath = command[command.index("-classpath") + 1]
        assert classpath.endswith("*")

    def test_cli_attaches_agent_and_forwards_scenario_arguments(
        self, root: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        call = Mock(return_value=0)
        monkeypatch.setattr(otel_conformance_java, "build_root", lambda: root)
        monkeypatch.setattr(otel_conformance_java.subprocess, "call", call)

        assert otel_conformance_java.main(
            [
                "run",
                PROJECT,
                MAIN,
                "library",
                "--agent",
                "--option",
                "value with spaces",
            ]
        ) == 0
        command = call.call_args.args[0]
        assert any(argument.startswith("-javaagent:") for argument in command)
        assert command[-6:] == [
            SCENARIO_LAUNCHER,
            MAIN,
            "library",
            "--agent",
            "--option",
            "value with spaces",
        ]
        assert call.call_args.kwargs["creationflags"] == (
            subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        )

    @pytest.mark.parametrize("override", [None, "true"])
    def test_cli_sets_agent_defaults_in_the_child_environment(
        self, root: Path, monkeypatch: pytest.MonkeyPatch, override: str | None
    ) -> None:
        names = (
            "JAVA_UTIL_LOGGING",
            "LOGBACK_APPENDER",
            "LOG4J_APPENDER",
            "JBOSS_LOGMANAGER_APPENDER",
            "RUNTIME_TELEMETRY",
        )
        expected = {
            f"OTEL_INSTRUMENTATION_{name}_ENABLED": override or "false"
            for name in names
        }
        for key in expected:
            monkeypatch.delenv(key, raising=False)
            if override is not None:
                monkeypatch.setenv(key, override)
        monkeypatch.setenv("OTEL_LOGS_EXPORTER", "otlp")
        call = Mock(return_value=0)
        monkeypatch.setattr(otel_conformance_java, "build_root", lambda: root)
        monkeypatch.setattr(otel_conformance_java.subprocess, "call", call)

        assert otel_conformance_java.main(["run", PROJECT, MAIN]) == 0
        env = call.call_args.kwargs["env"]
        assert {key: env[key] for key in expected} == expected
        assert env["OTEL_LOGS_EXPORTER"] == "otlp"

    def test_the_run_uses_its_prepared_jvm_not_the_build_jvm(
        self, root: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        build_java = root / "jdk 25" / "bin" / "java.exe"
        monkeypatch.setenv("JAVA_HOME", str(build_java.parent.parent))
        monkeypatch.setenv("PATH", "")
        project = "example:launcher"
        runtime_java = prepare_runtime(root, project, 27)

        assert gradle_command(root, f":{project}:prepareRuntime")[0] == str(
            build_java
        )
        runtime_command, _ = java_launch(root, f":{project}:", MAIN)
        build_command, _ = java_launch(root, PROJECT, MAIN)
        assert runtime_command[0] == str(runtime_java)
        assert build_command[0] == str(build_java)

    def test_direct_process_preserves_stdin_output_environment_and_exit(
        self, root: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv(
            "OTEL_EXPORTER_OTLP_ENDPOINT", "http://127.0.0.1:54321"
        )
        child = (
            "import os, sys; "
            "print(os.environ['OTEL_EXPORTER_OTLP_ENDPOINT']); "
            "print(sys.stdin.read()); "
            "print('diagnostic', file=sys.stderr); sys.exit(7)"
        )
        launcher = (
            "import sys, otel_conformance_java as java\n"
            f"java.java_launch = lambda *args, **kwargs: ([sys.executable, '-c', {child!r}], None)\n"
            "sys.exit(java.main(['run', 'project', 'Main']))\n"
        )
        completed = subprocess.run(
            [sys.executable, "-c", launcher],
            cwd=root,
            input="driver shutdown",
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
            creationflags=(
                subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
            ),
        )

        assert completed.returncode == 7
        assert completed.stdout.splitlines() == [
            "http://127.0.0.1:54321",
            "driver shutdown",
        ]
        assert completed.stderr.strip() == "diagnostic"


class TestRuntimeMetadata:
    @pytest.mark.parametrize(
        "metadata",
        [
            None,
            b"{",
            {"executable": "java"},
            {"agentRequired": None},
            {"agentRequired": "true"},
            {"agentRequired": 1},
        ],
    )
    def test_invalid_metadata_requires_prepare(
        self,
        root: Path,
        metadata: bytes | dict[str, object] | None,
    ) -> None:
        path = root / "build" / "scenario-runtime" / RUNTIME / JAVA_RUNTIME
        if metadata is None:
            path.unlink()
        elif isinstance(metadata, bytes):
            path.write_bytes(metadata)
        else:
            data = json.loads(path.read_text(encoding="utf-8"))
            path.write_text(json.dumps(data | metadata), encoding="utf-8")

        with pytest.raises(
            RuntimePreparationError, match=f"prepare {PROJECT}"
        ):
            java_launch(root, PROJECT, MAIN)

    def test_missing_agent_requirement_requires_prepare(self, root: Path) -> None:
        path = root / "build" / "scenario-runtime" / RUNTIME / JAVA_RUNTIME
        metadata = json.loads(path.read_text(encoding="utf-8"))
        del metadata["agentRequired"]
        path.write_text(json.dumps(metadata), encoding="utf-8")

        with pytest.raises(RuntimePreparationError, match=f"prepare {PROJECT}"):
            java_launch(root, PROJECT, MAIN)

    @pytest.mark.parametrize("jar", [AGENT_JAR, AGENT_CONTROL_JAR])
    def test_missing_agent_jar_fails_without_launching_java(
        self,
        root: Path,
        jar: str,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        (root / "build" / "scenario-runtime" / RUNTIME / "agent" / jar).unlink()
        monkeypatch.chdir(root)
        call = Mock()
        monkeypatch.setattr(otel_conformance_java.subprocess, "call", call)

        with pytest.raises(SystemExit) as error:
            otel_conformance_java.main(["run", PROJECT, MAIN])

        assert error.value.code == 1
        message = capsys.readouterr().err
        assert jar in message
        assert f"prepare {PROJECT}" in message
        call.assert_not_called()

    def test_missing_metadata_fails_without_launching_java(
        self,
        root: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        (root / "build" / "scenario-runtime" / RUNTIME / JAVA_RUNTIME).unlink()
        monkeypatch.chdir(root)
        monkeypatch.setenv("JAVA_HOME", str(root / "jdk 25"))
        call = Mock()
        monkeypatch.setattr(otel_conformance_java.subprocess, "call", call)

        with pytest.raises(SystemExit) as error:
            otel_conformance_java.main(["run", PROJECT, MAIN])

        assert error.value.code == 1
        assert f"prepare {PROJECT}" in capsys.readouterr().err
        call.assert_not_called()

    @pytest.mark.parametrize(
        "state",
        [
            "missing",
            pytest.param(
                "non-executable",
                marks=pytest.mark.skipif(
                    sys.platform == "win32",
                    reason="Windows does not use Unix execute permissions",
                ),
            ),
        ],
    )
    def test_unavailable_executable_requires_prepare(
        self, root: Path, state: str
    ) -> None:
        executable = root / "jdk 25" / "bin" / "java.exe"
        if state == "non-executable":
            executable.chmod(0o644)
        else:
            executable.unlink()

        with pytest.raises(
            RuntimePreparationError,
            match=f"Java 25 executable is unavailable: .*prepare {PROJECT}",
        ):
            java_launch(root, PROJECT, MAIN)
