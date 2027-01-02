# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""The session around a run: commands, ``setup``, and the data file.

A command the package got wrong is a failed scenario, not an exception, so
one bad ``run:`` entry doesn't take the whole run down with it. Running a
scenario needs weaver, so the tests that don't exercise it drive the session
directly.
"""

from __future__ import annotations

import json
import subprocess
import sys
from collections.abc import Mapping
from contextlib import nullcontext
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from typing import Literal, cast
from unittest.mock import Mock

import pytest

from opentelemetry.conformance import (
    AttributeMatcher,
    InstrumentationScopeExpectation,
    ServerSpec,
    SpanExpectation,
    SpanMatch,
    SpecError,
    WeaverSpec,
    _session,
    conformance_session,
    load_spec,
)
from opentelemetry.conformance._session import (
    ConformanceSession,
    _run_command,
    _start_weaver,
)

SPEC = """
instrumented_library: demo
instrumentation_library: demo-instrumentation
scenarios:
  inference:
    run: python inference.py
  tool_calling:
    run: python tool_calling.py
"""


def test_a_command_that_runs(tmp_path: Path) -> None:
    completed = _run_command(
        (sys.executable, "-c", "print('hello')"), cwd=tmp_path, env={}
    )

    assert completed.returncode == 0
    assert completed.stdout.strip() == "hello"


def test_a_command_that_does_not_exist(tmp_path: Path) -> None:
    completed = _run_command(
        ("definitely-not-a-command", "--flag"), cwd=tmp_path, env={}
    )

    assert completed.returncode == 1
    assert "definitely-not-a-command --flag" in completed.stderr


def test_a_command_that_overruns(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("OTEL_CONFORMANCE_SCENARIO_TIMEOUT", "0.5")

    completed = _run_command(
        (sys.executable, "-c", "import time; time.sleep(30)"),
        cwd=tmp_path,
        env={},
    )

    assert completed.returncode == 1
    assert "did not finish within" in completed.stderr


def test_weaver_starts_one_process() -> None:
    attempts: list[_FakeWeaver] = []

    def factory() -> _FakeWeaver:
        weaver = _FakeWeaver(fail_start=False)
        attempts.append(weaver)
        return weaver

    with _start_weaver(factory) as weaver:
        assert weaver is attempts[0]

    assert len(attempts) == 1
    assert attempts[0].starts == 1
    assert attempts[0].closes == 1


def test_weaver_startup_timeout_closes_without_retrying() -> None:
    attempts: list[_FakeWeaver] = []

    def factory() -> _FakeWeaver:
        weaver = _FakeWeaver(fail_start=True)
        attempts.append(weaver)
        return weaver

    with pytest.raises(TimeoutError), _start_weaver(factory):
        pass

    assert len(attempts) == 1
    assert attempts[0].starts == 1
    assert attempts[0].closes == 1


def test_weaver_closes_when_the_scenario_raises() -> None:
    weaver = _FakeWeaver(fail_start=False)

    with pytest.raises(RuntimeError, match="scenario failed"):
        with _start_weaver(lambda: weaver):
            raise RuntimeError("scenario failed")

    assert weaver.starts == 1
    assert weaver.closes == 1


class _FakeWeaver:
    def __init__(self, *, fail_start: bool) -> None:
        self.fail_start = fail_start
        self.starts = 0
        self.closes = 0

    def start(self) -> _FakeWeaver:
        self.starts += 1
        if self.fail_start:
            raise TimeoutError
        return self

    def close(self) -> None:
        self.closes += 1


def test_the_scenario_gets_exactly_the_environment_it_was_given(
    tmp_path: Path,
) -> None:
    completed = _run_command(
        (sys.executable, "-c", "import os; print(os.environ['DECLARED'])"),
        cwd=tmp_path,
        env={"DECLARED": "value"},
    )

    assert completed.returncode == 0
    assert completed.stdout.strip() == "value"


def test_scope_expectation_is_rendered_beside_declared_policies(
    directory: Path, tmp_path: Path
) -> None:
    policies = directory / "policies"
    policies.mkdir()
    (policies / "declared.rego").write_text("package live_check_advice\n")
    opened = session(directory, tmp_path / "data.json")
    scenario = replace(
        opened.spec.scenarios["inference"],
        spans=(
            SpanExpectation(
                match=SpanMatch(
                    attributes={"operation": "chat"},
                    kind="SPAN_KIND_CLIENT",
                    name="chat demo",
                ),
                instrumentation_scope=InstrumentationScopeExpectation(
                    schema_url=AttributeMatcher(present=True)
                ),
            ),
        ),
    )

    with opened._scenario_policies(
        scenario, WeaverSpec(policies=("policies",))
    ) as rendered:
        assert rendered == [str(directory / "policies"), rendered[-1]]
        scope_policy = (
            Path(rendered[-1]) / "instrumentation_scope_validation.rego"
        ).read_text()
        expectation, _ = json.JSONDecoder().raw_decode(
            scope_policy.split("_otel_scope_expectation := ", 1)[1]
        )
        assert expectation == {
            "global": {
                "name": {"present": True},
                "schema_url": {"present": True},
            },
            "spans": [
                {
                    "match": {
                        "attributes": {"operation": "chat"},
                        "kind": "client",
                        "name": "chat demo",
                    },
                    "scope": {"schema_url": {"present": True}},
                }
            ],
        }


def test_generated_scope_policy_does_not_replace_a_declared_policy(
    directory: Path, tmp_path: Path
) -> None:
    policies = directory / "policies"
    policies.mkdir()
    (policies / "instrumentation_scope_validation.rego").write_text(
        "package live_check_advice\n"
    )
    opened = session(directory, tmp_path / "data.json")
    scenario = opened.spec.scenarios["inference"]

    with pytest.raises(SpecError, match="conflicts with generated policy"):
        with opened._scenario_policies(
            scenario, WeaverSpec(policies=("policies",))
        ):
            pass


def test_declared_policy_files_with_the_same_name_are_all_kept(
    directory: Path, tmp_path: Path
) -> None:
    for name in ("shared", "scenario"):
        (directory / name).mkdir()
        (directory / name / "checks.rego").write_text(f"# {name}\n")
    opened = session(directory, tmp_path / "data.json")
    scenario = opened.spec.scenarios["inference"]

    with opened._scenario_policies(
        scenario,
        WeaverSpec(policies=("shared/checks.rego", "scenario/checks.rego")),
    ) as rendered:
        assert len(rendered) == 1
        contents = sorted(
            p.read_text()
            for p in Path(rendered[0]).iterdir()
            if p.name != "instrumentation_scope_validation.rego"
        )
        assert contents == ["# scenario\n", "# shared\n"]


def test_generated_scope_policy_does_not_replace_a_declared_policy_file(
    directory: Path, tmp_path: Path
) -> None:
    (directory / "instrumentation_scope_validation.rego").write_text(
        "package live_check_advice\n"
    )
    opened = session(directory, tmp_path / "data.json")
    scenario = opened.spec.scenarios["inference"]

    with pytest.raises(SpecError, match="conflicts with generated policy"):
        with opened._scenario_policies(
            scenario,
            WeaverSpec(policies=("instrumentation_scope_validation.rego",)),
        ):
            pass


@pytest.fixture
def directory(tmp_path: Path) -> Path:
    (tmp_path / "conformance.yaml").write_text(SPEC)
    return tmp_path


def session(
    directory: Path,
    data_file: Path,
    setup: tuple[str, ...] | None = None,
    report_dir: Path | None = None,
    otlp_protocol: Literal["grpc", "http/protobuf"] = "grpc",
) -> ConformanceSession:
    return ConformanceSession(
        replace(
            load_spec(directory),
            setup=setup,
            otlp_protocol=otlp_protocol,
        ),
        report_dir if report_dir is not None else directory / "reports",
        variables={"ROOT": str(directory)},
        weaver=WeaverSpec(registry="model"),
        env={},
        data_file=data_file,
        build_data=lambda reports, spec: {
            "library": spec.instrumented_library,
            "reports": reports.name,
        },
    )


def test_weaver_gets_distinct_ports(
    directory: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pytest.importorskip("opentelemetry.test.weaver_live_check")

    received: dict[str, object] = {}

    def construct(**kwargs: object) -> None:
        received.update(kwargs)
        raise RuntimeError("weaver configured")

    monkeypatch.setattr(
        "opentelemetry.test.weaver_live_check.WeaverLiveCheck", construct
    )

    with pytest.raises(RuntimeError, match="weaver configured"):
        session(directory, tmp_path / "data.json").run("inference")

    extra_args = cast("list[str]", received["extra_args"])
    http_args = [a for a in extra_args if a.startswith("--otlp-http-port=")]
    assert len(http_args) == 1
    ports = {
        received["otlp_port"],
        received["admin_port"],
        int(http_args[0].partition("=")[2]),
    }
    assert len(ports) == 3


def test_weaver_stop_timeout_ignores_fractional_seconds(
    directory: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    live_check = pytest.importorskip("opentelemetry.test.weaver_live_check")
    monkeypatch.setenv("OTEL_CONFORMANCE_WEAVER_STOP_TIMEOUT", "0.5")
    weaver = Mock(otlp_endpoint="http://127.0.0.1:4317")
    weaver.end.return_value = live_check.LiveCheckReport(
        {"statistics": {}, "samples": []}
    )
    monkeypatch.setattr(
        live_check, "WeaverLiveCheck", Mock(return_value=weaver)
    )
    monkeypatch.setattr(
        _session,
        "_run_command",
        Mock(return_value=subprocess.CompletedProcess([], 0)),
    )

    session(directory, tmp_path / "data.json").run("inference")

    weaver.end.assert_called_once_with(timeout=120)
    assert isinstance(weaver.end.call_args.kwargs["timeout"], int)


def test_weaver_gets_startup_timeout_and_config(
    directory: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pytest.importorskip("opentelemetry.test.weaver_live_check")
    monkeypatch.setenv("OTEL_CONFORMANCE_WEAVER_STARTUP_TIMEOUT", "2.5")
    monkeypatch.setenv("OTEL_CONFORMANCE_WEAVER_INACTIVITY_TIMEOUT", "0.5")
    received: dict[str, object] = {}

    def construct(**kwargs: object) -> None:
        received.update(kwargs)
        raise RuntimeError("weaver configured")

    monkeypatch.setattr(
        "opentelemetry.test.weaver_live_check.WeaverLiveCheck", construct
    )

    opened = session(directory, tmp_path / "data.json")
    opened._weaver = WeaverSpec(  # noqa: SLF001
        registry="model", config="weaver.toml", advice_data="advice.json"
    )
    with pytest.raises(RuntimeError, match="weaver configured"):
        opened.run("inference")

    assert received["startup_timeout"] == 2.5
    assert received["inactivity_timeout"] == 300
    assert isinstance(received["inactivity_timeout"], int)
    assert received["config"] == str(directory / "weaver.toml")
    assert received["advice_data"] == str(directory / "advice.json")
    extra_args = cast("list[str]", received["extra_args"])
    assert "--config" not in extra_args
    assert "--advice-data" not in extra_args


@pytest.mark.parametrize("index", [None, 3])
@pytest.mark.parametrize(
    ("otlp_protocol", "otlp_endpoint"),
    [
        ("grpc", "http://localhost:4317"),
        ("http/protobuf", "http://127.0.0.1:12345"),
    ],
)
def test_scenario_uses_only_generic_otlp_configuration(
    directory: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    otlp_protocol: Literal["grpc", "http/protobuf"],
    otlp_endpoint: str,
    index: int | None,
) -> None:
    captured: dict[str, str] = {}

    def run(
        command: tuple[str, ...],
        *,
        cwd: Path,
        env: dict[str, str],
    ) -> subprocess.CompletedProcess[str]:
        captured.update(env)
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(_session, "_run_command", run)
    for signal in ("TRACES", "METRICS", "LOGS"):
        monkeypatch.setenv(
            f"OTEL_EXPORTER_OTLP_{signal}_ENDPOINT",
            "http://example.com:4317",
        )
        monkeypatch.setenv(
            f"OTEL_EXPORTER_OTLP_{signal}_PROTOCOL",
            "ambient",
        )
        monkeypatch.setenv(f"OTEL_EXPORTER_OTLP_{signal}_COMPRESSION", "gzip")
    opened = session(
        directory,
        tmp_path / "data.json",
        otlp_protocol=otlp_protocol,
    )

    opened._execute(  # noqa: SLF001
        replace(opened.spec.scenarios["inference"], index=index),
        otlp_endpoint,
    )

    assert captured["OTEL_EXPORTER_OTLP_ENDPOINT"] == otlp_endpoint
    assert captured["OTEL_EXPORTER_OTLP_PROTOCOL"] == otlp_protocol
    if index is not None:
        assert captured["OTEL_CONFORMANCE_SCENARIO_INDEX"] == str(index)
    for signal in ("TRACES", "METRICS", "LOGS"):
        assert f"OTEL_EXPORTER_OTLP_{signal}_ENDPOINT" not in captured
        assert f"OTEL_EXPORTER_OTLP_{signal}_PROTOCOL" not in captured
        assert f"OTEL_EXPORTER_OTLP_{signal}_COMPRESSION" not in captured
    if otlp_protocol == "http/protobuf":
        assert captured["OTEL_EXPORTER_OTLP_COMPRESSION"] == "none"


def test_a_complete_run_writes_the_data_file(
    directory: Path, tmp_path: Path
) -> None:
    data_file = tmp_path / "nested" / "data.json"
    opened = session(directory, data_file)
    opened._ran.update(["inference", "tool_calling"])

    opened.close()

    assert json.loads(data_file.read_text()) == {
        "library": "demo",
        "reports": "reports",
    }


def test_a_filtered_run_leaves_the_data_file_alone(
    directory: Path, tmp_path: Path
) -> None:
    """A reduction over the reports only holds across a whole run."""
    data_file = tmp_path / "data.json"
    opened = session(directory, data_file)
    opened._ran.add("inference")

    opened.close()

    assert not data_file.exists()


def test_a_skipped_scenario_completes_the_run_without_starting(
    directory: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        _session, "_start_weaver", lambda _: pytest.fail("started weaver")
    )
    data_file = tmp_path / "data.json"
    opened = session(directory, data_file)
    skipped = replace(opened.spec.scenarios["tool_calling"], skip="No tools.")
    opened._spec = replace(  # noqa: SLF001
        opened.spec,
        scenarios={**opened.spec.scenarios, "tool_calling": skipped},
    )
    opened._ran.add("inference")
    stale = opened._report_dir / "tool_calling.json"
    stale.parent.mkdir(parents=True, exist_ok=True)
    stale.write_text("{}")
    nested = stale.parent / "old" / "archive" / stale.name
    nested.parent.mkdir(parents=True)
    nested.write_text("{}")
    unrelated = nested.with_name("metadata.json")
    unrelated.write_text("{}")

    report = opened.run("tool_calling")

    assert (report.skipped, report.failures, report.violations) == (
        "No tools.",
        [],
        [],
    )
    assert not stale.exists()
    assert not nested.exists()
    assert unrelated.exists()
    opened.close()
    assert data_file.exists()


def test_a_run_that_raised_leaves_the_data_file_alone(
    directory: Path, tmp_path: Path
) -> None:
    """Its reports cover part of a run; reducing them would commit a half-run."""
    data_file = tmp_path / "data.json"

    with pytest.raises(RuntimeError, match="harness"):
        with session(directory, data_file) as opened:
            opened._ran.update(["inference", "tool_calling"])
            raise RuntimeError("the harness broke")

    assert not data_file.exists()


def test_a_run_whose_scenarios_failed_still_writes_the_data_file(
    directory: Path, tmp_path: Path
) -> None:
    """A violation is the result, not an error — the run still reduces."""
    data_file = tmp_path / "data.json"

    with session(directory, data_file) as opened:
        opened._ran.update(["inference", "tool_calling"])

    assert json.loads(data_file.read_text()) == {
        "library": "demo",
        "reports": "reports",
    }


def test_setup_is_optional(directory: Path, tmp_path: Path) -> None:
    assert session(directory, tmp_path / "data.json").setup() is None


def test_setup_runs_the_declared_command(
    directory: Path, tmp_path: Path
) -> None:
    completed = session(
        directory,
        tmp_path / "data.json",
        setup=(sys.executable, "-c", "print('prepared')"),
    ).setup()

    assert completed is not None
    assert completed.stdout.strip() == "prepared"


def test_a_failing_setup_stops_the_session(
    directory: Path, tmp_path: Path
) -> None:
    opened = session(
        directory,
        tmp_path / "data.json",
        setup=(sys.executable, "-c", "raise SystemExit(3)"),
    )

    with pytest.raises(RuntimeError, match="setup command"):
        opened.setup()


def test_declared_paths_resolve_against_the_package(
    directory: Path, tmp_path: Path
) -> None:
    """A path in a config file reads as relative to that file."""
    opened = session(directory, tmp_path / "data.json")

    # Use tmp_path's anchor so Path.is_absolute() recognizes this on Windows;
    # a rooted path without a drive is not absolute to pathlib.
    absolute = str(Path(tmp_path.anchor) / "absolute" / "model")

    assert opened._resolve_path("model") == str(directory / "model")
    assert opened._resolve_path("${ROOT}/model") == str(directory / "model")
    assert opened._resolve_path(absolute) == absolute


@pytest.mark.parametrize(
    ("action", "expected_action"),
    [
        (
            {"request": {"method": "POST", "path": "/items"}},
            '{"request":{"method":"POST","path":"/items"}}',
        ),
        (
            {
                "kind": "prepared_query",
                "sql": "SELECT ${1}, ${2}",
                "parameters": [
                    {"type": "integer", "value": 7},
                    {"type": "integer", "value": -2},
                ],
            },
            '{"kind":"prepared_query","parameters":[{"type":"integer","value":7},'
            '{"type":"integer","value":-2}],"sql":"SELECT ${1}, ${2}"}',
        ),
    ],
)
def test_contract_selection_is_injected_into_the_scenario_process(
    directory: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    action: dict[str, object],
    expected_action: str,
) -> None:
    captured: dict[str, str] = {}

    def run(
        command: tuple[str, ...], *, cwd: Path, env: Mapping[str, str]
    ) -> subprocess.CompletedProcess[str]:
        del command, cwd
        captured.update(env)
        return subprocess.CompletedProcess([], 0, "", "")

    monkeypatch.setattr(_session, "_run_command", run)
    opened = session(directory, tmp_path / "data.json")
    scenario = replace(
        opened.spec.scenarios["inference"],
        index=3,
        action=action,
    )

    opened._execute(scenario, "http://collector")

    assert captured["OTEL_CONFORMANCE_SCENARIO_INDEX"] == "3"
    assert captured["OTEL_CONFORMANCE_SCENARIO_ACTION"] == expected_action


def test_a_missing_registry_is_a_spec_error(
    directory: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Opening a session looks for weaver before it reads the registry, and
    # this is the one test here that goes in through the front door.
    monkeypatch.setattr(_session, "check_weaver", lambda: None)
    with pytest.raises(SpecError, match="no weaver registry"):
        with conformance_session(directory):
            pass


def test_a_preloaded_spec_is_not_read_again(
    directory: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    spec = load_spec(directory)
    monkeypatch.setattr(_session, "check_weaver", lambda: None)
    monkeypatch.setattr(
        _session,
        "load_spec",
        lambda path: pytest.fail(f"reloaded {path}"),
    )

    with conformance_session(
        directory,
        data_file=tmp_path / "data.json",
        weaver=WeaverSpec(registry="model"),
        spec=spec,
    ) as opened:
        assert opened.spec is spec


def test_started_server_url_reaches_scenario_and_declared_env(
    directory: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    captured: dict[str, str] = {}

    def run(
        command: tuple[str, ...], *, cwd: Path, env: Mapping[str, str]
    ) -> subprocess.CompletedProcess[str]:
        del command, cwd
        captured.update(env)
        return subprocess.CompletedProcess([], 0, "", "")

    monkeypatch.setattr(_session, "check_weaver", lambda: None)
    monkeypatch.setattr(
        _session,
        "Server",
        lambda *args, **kwargs: nullcontext(
            SimpleNamespace(url="http://mock-server:1234")
        ),
    )
    monkeypatch.setattr(_session, "_run_command", run)
    monkeypatch.setenv("MOCK_SERVER_URL", "http://ambient")
    monkeypatch.delenv("CUSTOM_BASE_URL", raising=False)
    spec = load_spec(directory)
    spec = replace(
        spec,
        server=ServerSpec(health="/"),
        env={"CUSTOM_BASE_URL": "${MOCK_SERVER_URL}/v1"},
    )

    with conformance_session(
        directory,
        data_file=tmp_path / "data.json",
        variables={"MOCK_SERVER_URL": "http://variable"},
        weaver=WeaverSpec(registry="model"),
        server=ServerSpec(run=("serve",)),
        spec=spec,
    ) as opened:
        completed = opened._execute(
            spec.scenarios["inference"], "http://collector"
        )

    assert completed.returncode == 0
    assert captured["MOCK_SERVER_URL"] == "http://mock-server:1234"
    assert captured["CUSTOM_BASE_URL"] == "http://mock-server:1234/v1"


def test_a_scenario_replaces_only_its_own_report(
    directory: Path, tmp_path: Path
) -> None:
    """Running one scenario mustn't discard what the others last reported."""
    reports = tmp_path / "reports"
    reports.mkdir()
    (reports / "inference.json").write_text('{"run": "first"}')
    (reports / "tool_calling.json").write_text('{"run": "first"}')

    opened = session(directory, tmp_path / "data.json", report_dir=reports)
    opened._dump(
        "inference", SimpleNamespace(to_dict=lambda: {"run": "second"})
    )

    assert json.loads((reports / "inference.json").read_text()) == {
        "run": "second"
    }
    assert json.loads((reports / "tool_calling.json").read_text()) == {
        "run": "first"
    }


def test_a_complete_run_removes_only_immediate_nested_duplicates(
    directory: Path, tmp_path: Path
) -> None:
    reports = tmp_path / "reports"
    reports.mkdir()
    (reports / "inference.json").write_text("{}")
    (reports / "tool_calling.json").write_text("{}")
    unrelated = reports / "metadata.json"
    unrelated.write_text("{}")
    nested = reports / "old"
    nested.mkdir()
    nested_stale = nested / "inference.json"
    nested_stale.write_text("{}")
    nested_unrelated = nested / "metadata.json"
    nested_unrelated.write_text("{}")
    deep = nested / "unrelated"
    deep.mkdir()
    deep_duplicate = deep / "inference.json"
    deep_duplicate.write_text("{}")
    opened = session(directory, tmp_path / "data.json", report_dir=reports)
    opened._ran.update(opened.spec.scenarios)

    opened.close()

    assert not nested_stale.exists()
    assert unrelated.exists()
    assert nested_unrelated.exists()
    assert deep_duplicate.exists()


def test_reports_default_to_inside_the_scenario_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Sibling implementations run the same scenario names; keep them apart."""
    monkeypatch.chdir(tmp_path)
    scenarios = Path("gen-ai/python/openai/opentelemetry")

    assert (
        _session._default_report_dir(scenarios)
        == scenarios / _session.DEFAULT_REPORT_DIR
    )


def test_the_default_report_dir_does_not_move_with_the_working_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """pytest and a shell pick different ones; the reports land in one place."""
    scenarios = tmp_path / "gen-ai" / "python" / "openai" / "opentelemetry"
    scenarios.mkdir(parents=True)
    here = tmp_path / "here"
    here.mkdir()

    monkeypatch.chdir(tmp_path)
    from_root = _session._default_report_dir(scenarios)
    monkeypatch.chdir(here)

    assert _session._default_report_dir(scenarios) == from_root
