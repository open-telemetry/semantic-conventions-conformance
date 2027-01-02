# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Collect ``conformance.yaml`` as a test file, one test per scenario.

A scenario directory already says everything a test needs — how to run each
program and what it must produce — so pytest collects the YAML directly rather
than each repo writing a module to point at it. ``pytest tests/`` reports
``conformance.yaml::inference``.

The session is opened once per directory and closed when the run ends, which
is what lets a complete run write its data file. Which session — which
registry, server and reduction — comes from the ``runner:`` key the directory
declares.
"""

from __future__ import annotations

import os
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest

from ._registry import WeaverNotInstalledError, check_weaver
from ._runners import resolve as resolve_runner
from ._session import DEFAULT_DATA_FILE, DEFAULT_REPORT_DIR
from ._spec import SPEC_FILE, SpecError, load_spec

if TYPE_CHECKING:
    from ._session import ConformanceSession, SessionFactory
    from ._spec import PackageSpec

_SESSIONS = pytest.StashKey[dict[Path, "ConformanceSession"]]()
_SPECS = pytest.StashKey[dict[Path, "PackageSpec"]]()
_STACK = pytest.StashKey[ExitStack]()


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.getgroup("conformance").addoption(
        "--conformance-output-dir",
        type=Path,
        metavar="DIR",
        help="write weaver reports and data files under DIR, in one folder "
        "per conformance directory, instead of next to each "
        f"{SPEC_FILE}",
    )


def pytest_configure(config: pytest.Config) -> None:
    config.stash[_SESSIONS] = {}
    config.stash[_SPECS] = {}
    config.stash[_STACK] = ExitStack()


def pytest_unconfigure(config: pytest.Config) -> None:
    # Closing writes each session's data file, which must happen even when the
    # run failed.
    stack = config.stash.get(_STACK, None)
    if stack is not None:
        stack.close()


def pytest_collect_file(
    file_path: Path, parent: pytest.Collector
) -> pytest.Collector | None:
    if file_path.name != SPEC_FILE:
        return None
    return ConformanceFile.from_parent(  # pyright: ignore[reportUnknownMemberType]
        parent, path=file_path
    )


class ConformanceFile(pytest.File):
    """One scenario directory: its declared scenarios become the tests."""

    def collect(self) -> Any:
        try:
            spec = load_spec(self.path.parent)
        except SpecError as error:
            raise pytest.Collector.CollectError(str(error)) from error
        self.config.stash[_SPECS][self.path.parent] = spec
        for name, scenario in spec.scenarios.items():
            item = ConformanceItem.from_parent(  # pyright: ignore[reportUnknownMemberType]
                self, name=scenario.display_name
            )
            item.scenario_name = name
            yield item


class ConformanceItem(pytest.Item):
    """One scenario, run under its own live-check."""

    scenario_name: str

    def runtest(self) -> None:
        session = _session_for(self.config, self.path.parent)
        report = session.run(self.scenario_name)
        if report.skipped is not None:
            pytest.skip(report.skipped)
        problems = [*report.failures, *report.violations]
        if problems:
            raise ConformanceFailure("\n".join(problems))

    def repr_failure(self, excinfo: Any, style: Any = None) -> str:
        if isinstance(excinfo.value, ConformanceFailure):
            return str(excinfo.value)
        # The base returns a rich representation; the caller only wants
        # something to print.
        return str(super().repr_failure(excinfo, style))

    def reportinfo(self) -> tuple[Path, int, str]:
        return self.path, 0, self.name


class ConformanceFailure(Exception):
    """What a scenario got wrong, already formatted by the runner."""


def _session_for(config: pytest.Config, directory: Path) -> ConformanceSession:
    """The session for ``directory``, opened once and shared by its scenarios.

    Shared so a declared server and the ``setup`` command run once rather than
    per scenario; weaver is still started and ended around each one.
    """
    sessions = config.stash[_SESSIONS]
    if directory in sessions:
        return sessions[directory]

    try:
        check_weaver()
    except WeaverNotInstalledError as error:
        pytest.skip(str(error))

    specs = config.stash[_SPECS]
    spec = specs.get(directory)
    if spec is None:
        spec = load_spec(directory)
        specs[directory] = spec
    factory: SessionFactory = resolve_runner(directory, spec=spec)
    report_dir, data_file = _output_paths(config, directory)
    session = config.stash[_STACK].enter_context(
        factory(
            directory, report_dir=report_dir, data_file=data_file, spec=spec
        )
    )
    sessions[directory] = session
    return session


def _output_paths(
    config: pytest.Config, directory: Path
) -> tuple[Path | None, Path | None]:
    """Where ``directory`` writes its reports and data file.

    ``None`` leaves both to the session's defaults. Under
    ``--conformance-output-dir`` paths are relative to where pytest was
    invoked, so separate package rootdirs keep their own outputs.
    """
    output_dir: Path | None = config.getoption("--conformance-output-dir")
    if output_dir is None:
        return None, None
    invocation_dir = config.invocation_params.dir
    try:
        name = directory.relative_to(invocation_dir)
    except ValueError:
        # Outside the invocation directory, where the whole path can be too long for one
        # folder name. The hash keeps directories with the same name apart.
        digest = sha256(os.fsencode(directory)).hexdigest()[:16]
        name = Path("outside-invocation-dir", digest, directory.name)
    output = invocation_dir / output_dir / name
    return output / DEFAULT_REPORT_DIR.name, output / DEFAULT_DATA_FILE
