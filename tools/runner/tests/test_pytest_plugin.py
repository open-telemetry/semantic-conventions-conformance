# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Collecting ``conformance.yaml`` as a test file.

A scenario directory already declares everything a test needs, so no repo
should have to write a module that points at it. These run pytest inside
pytest, with a stub factory standing in for a real session — starting weaver
is the session's job, not the plugin's.
"""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import pytest

from opentelemetry.conformance import (
    ScenarioReport,
    WeaverNotInstalledError,
    _runners,
    pytest_plugin,
)

pytest_plugins = ["pytester"]

SPEC = """
runner: demo-conformance
instrumented_library: demo
instrumentation_library: demo-instrumentation
scenarios:
  inference:
    run: python inference.py
  tool_calling:
    run: python tool_calling.py
"""


class FakeSession:
    """A session that never starts weaver, failing whichever scenarios it is told."""

    def __init__(
        self,
        failing: frozenset[str],
        skipped: dict[str, str] | None = None,
    ) -> None:
        self._failing = failing
        self._skipped = skipped or {}

    def run(self, name: str) -> ScenarioReport:
        return ScenarioReport(
            name=name,
            failures=[f"{name}: nope"] if name in self._failing else [],
            skipped=self._skipped.get(name),
        )


@pytest.fixture(name="scenarios")
def _scenarios(pytester: pytest.Pytester, monkeypatch: pytest.MonkeyPatch):
    """A scenario directory, with a stub wrapper registered for its ``runner:``.

    ``pytester`` runs the inner pytest in this process, so both patches reach
    it — and both are undone afterwards, which registering the stub from a
    generated conftest would not be.
    """
    monkeypatch.setattr(pytest_plugin, "check_weaver", lambda: None)

    def build(
        failing: frozenset[str] = frozenset(),
        skipped: dict[str, str] | None = None,
    ) -> None:
        @contextmanager
        def factory(directory: Path, **_kwargs: object):
            # Where the session was opened, for the test that counts them.
            with Path("opened.log").open("a") as log:
                log.write(f"{directory}\n")
            yield FakeSession(failing, skipped)

        entry = SimpleNamespace(
            name="demo-conformance",
            value="tests:factory",
            load=lambda: factory,
        )
        monkeypatch.setattr(_runners, "entry_points", lambda group: [entry])
        pytester.makefile(".yaml", **{"conformance/conformance": SPEC})

    return build


def test_each_declared_scenario_becomes_a_test(pytester, scenarios) -> None:
    scenarios()

    result = pytester.runpytest("-v")

    result.assert_outcomes(passed=2)
    result.stdout.fnmatch_lines(
        ["*conformance.yaml::inference*", "*conformance.yaml::tool_calling*"]
    )


def test_a_skipped_scenario_is_a_skipped_test(pytester, scenarios) -> None:
    scenarios(skipped={"tool_calling": "No tool API."})

    result = pytester.runpytest("-rs")

    result.assert_outcomes(passed=1, skipped=1)
    result.stdout.fnmatch_lines(["SKIPPED*No tool API."])


def test_list_entries_use_descriptions_without_merging_duplicates(
    pytester, scenarios
) -> None:
    scenarios()
    conformance = pytester.path / "conformance"
    (conformance / "contract.yaml").write_text(
        """
description: Repeated-label contract.
scenarios:
  - description: Repeated human label.
    action: {kind: first}
    expect: {}
  - description: Repeated human label.
    action: {kind: second}
    expect: {}
"""
    )
    (conformance / "conformance.yaml").write_text(
        """
runner: demo-conformance
instrumented_library: demo
instrumentation_library: demo-instrumentation
scenario_contract: contract.yaml
scenario_run: python client.py
"""
    )

    result = pytester.runpytest("-v")

    result.assert_outcomes(passed=2)
    output = result.stdout.str()
    assert "conformance.yaml::[0] Repeated human label. PASSED" in output
    assert "conformance.yaml::[1] Repeated human label. PASSED" in output


def test_a_scenarios_failures_are_the_test_failure(
    pytester, scenarios
) -> None:
    scenarios(failing=frozenset({"inference"}))

    result = pytester.runpytest()

    result.assert_outcomes(passed=1, failed=1)
    result.stdout.fnmatch_lines(["*inference: nope*"])


def test_one_session_is_shared_by_a_directory(pytester, scenarios) -> None:
    """So a declared server and `setup` run once, not per scenario."""
    scenarios()

    result = pytester.runpytest()

    result.assert_outcomes(passed=2)
    opened = (pytester.path / "opened.log").read_text().splitlines()
    assert len(opened) == 1, opened


@pytest.fixture(name="outputs")
def _outputs(
    monkeypatch: pytest.MonkeyPatch,
) -> dict[Path, tuple[Path | None, Path | None]]:
    """Where each directory's session was told to write its files."""
    outputs: dict[Path, tuple[Path | None, Path | None]] = {}

    @contextmanager
    def factory(
        directory: Path,
        *,
        report_dir: Path | None,
        data_file: Path | None,
        **_kwargs: object,
    ):
        outputs[directory] = (report_dir, data_file)
        yield FakeSession(frozenset())

    monkeypatch.setattr(
        pytest_plugin, "resolve_runner", lambda *_args, **_kwargs: factory
    )
    return outputs


@pytest.mark.parametrize("output_dir", [None, "results"])
def test_output_dir_holds_every_directorys_files(
    pytester, scenarios, outputs, output_dir
) -> None:
    scenarios()
    pytester.makefile(".yaml", **{"other/conformance": SPEC})

    arguments = ["--conformance-output-dir", output_dir] if output_dir else []
    result = pytester.runpytest(*arguments)

    result.assert_outcomes(passed=4)
    expected = {
        pytester.path / name: (
            (folder / "weaver-reports", folder / "data.json")
            if output_dir
            else (None, None)
        )
        for name in ("conformance", "other")
        for folder in [pytester.path / "results" / name]
    }
    assert outputs == expected


def test_output_dir_keeps_separate_package_rootdirs(
    pytester, scenarios, outputs
) -> None:
    scenarios()
    for package in ("package-a", "package-b"):
        directory = Path(package) / "tests" / "conformance"
        pytester.makefile(".yaml", **{str(directory / "conformance"): SPEC})

        result = pytester.runpytest(
            "--rootdir", package, "--conformance-output-dir", "results", directory
        )

        result.assert_outcomes(passed=2)
        folder = pytester.path / "results" / directory
        assert outputs[pytester.path / directory] == (
            folder / "weaver-reports",
            folder / "data.json",
        )


def test_output_dir_outside_invocation_dir(
    pytester, scenarios, outputs, monkeypatch
) -> None:
    scenarios()
    outside = pytester.path / "conformance"
    repo = pytester.mkdir("repo")
    monkeypatch.chdir(repo)
    inside = repo / outside.relative_to(outside.anchor)
    inside.mkdir(parents=True)
    (inside / "conformance.yaml").write_text(SPEC)

    result = pytester.runpytest(
        "--rootdir", repo, "--conformance-output-dir", "results", repo, outside
    )

    result.assert_outcomes(passed=4)
    assert outputs.keys() == {inside, outside}
    assert outputs[inside] != outputs[outside]
    for files in outputs.values():
        for file in files:
            assert file.is_relative_to(repo / "results")


def test_output_folder_outside_invocation_dir_has_short_names(tmp_path) -> None:
    config = SimpleNamespace(
        getoption=lambda _option: Path("results"),
        invocation_params=SimpleNamespace(dir=tmp_path / "repo"),
    )
    deep = tmp_path.joinpath(*["d" * 65] * 4)

    for file in pytest_plugin._output_paths(config, deep):
        assert max(map(len, file.parts)) <= 255


def test_collection_and_execution_share_one_loaded_spec(
    pytester, scenarios, monkeypatch
) -> None:
    scenarios()
    loads: list[Path] = []
    load_spec = pytest_plugin.load_spec

    def counted_load_spec(directory: Path):
        loads.append(directory)
        return load_spec(directory)

    monkeypatch.setattr(pytest_plugin, "load_spec", counted_load_spec)

    result = pytester.runpytest()

    result.assert_outcomes(passed=2)
    assert len(loads) == 1


def test_a_broken_spec_is_a_collection_error(pytester, scenarios) -> None:
    scenarios()
    pytester.makefile(
        ".yaml",
        **{
            "conformance/conformance": "instrumented_library: demo\ninstrumentation_library: demo-instrumentation\n"
        },
    )

    result = pytester.runpytest()

    result.stdout.fnmatch_lines(["*declares no scenarios*"])


def test_without_weaver_the_scenarios_skip(
    pytester, scenarios, monkeypatch
) -> None:
    """A machine without the binary shouldn't fail an unrelated test run."""
    scenarios()

    def missing() -> None:
        raise WeaverNotInstalledError("weaver is not on PATH")

    monkeypatch.setattr(pytest_plugin, "check_weaver", missing)

    # -rs: the skip reason says what to install, and is worth asserting.
    result = pytester.runpytest("-rs")

    result.assert_outcomes(skipped=2)
    result.stdout.fnmatch_lines(["*weaver is not on PATH*"])
