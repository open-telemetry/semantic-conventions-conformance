# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Structured expectations on metric data points and event records."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from opentelemetry.conformance import (
    ScenarioSpec,
    SignalExpectation,
    SpecError,
    load_spec,
)
from opentelemetry.conformance._checks import Findings, check
from opentelemetry.conformance._coverage import coverage
from opentelemetry.test.weaver_live_check import LiveCheckReport

DURATION = "gen_ai.client.operation.duration"
DETAILS = "gen_ai.client.inference.operation.details"
KINDS = pytest.mark.parametrize(
    ("kind", "name", "record"),
    [("metric", DURATION, "data point"), ("event", DETAILS, "log record")],
)
OPENAI = {"gen_ai.provider.name": "openai", "gen_ai.response.model": "gpt-4o"}
BEDROCK = {
    "gen_ai.provider.name": "aws.bedrock",
    "gen_ai.response.model": "nova-lite",
}


def _load(tmp_path: Path, scenario: dict[str, Any]) -> ScenarioSpec:
    # JSON is YAML, which keeps the expectations below plain Python.
    (tmp_path / "conformance.yaml").write_text(
        json.dumps(
            {
                "instrumented_library": "demo",
                "instrumentation_library": "demo-instrumentation",
                "scenarios": {"chat": {"run": "true", **scenario}},
            }
        ),
        encoding="utf-8",
    )
    return load_spec(tmp_path).scenarios["chat"]


def _expectation(
    name: str, expected: dict[str, Any], **selector: Any
) -> dict[str, Any]:
    return {
        "match": {"name": name, **selector},
        "expect": {"attributes": expected},
    }


def _report(
    kind: str,
    name: str,
    *records: dict[str, Any],
    exports: int = 1,
    rejected: str | None = None,
) -> LiveCheckReport:
    """What Weaver reports for ``records`` exported ``exports`` times."""
    carried = [
        {
            "attributes": [
                {
                    "name": key,
                    "value": value,
                    "live_check_result": {
                        "all_advice": [{"id": "type_mismatch"}]
                        if key == rejected
                        else []
                    },
                }
                for key, value in record.items()
            ]
        }
        for record in records
    ]
    samples: list[dict[str, Any]] = (
        [{"metric": {"name": name, "data_points": carried}}]
        if kind == "metric"
        else [{"log": {"event_name": name, **record}} for record in carried]
    )
    return LiveCheckReport(
        {
            "samples": samples * exports,
            "statistics": {f"seen_registry_{kind}s": {name: exports}},
        }
    )


def _check(
    tmp_path: Path,
    kind: str,
    expectations: list[Any],
    report: LiveCheckReport,
    **scenario: Any,
) -> Findings:
    return check(
        _load(tmp_path, {f"{kind}s": expectations, **scenario}), report
    )


@KINDS
def test_name_checks_skip_record_observation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    kind: str,
    name: str,
    record: str,
) -> None:
    monkeypatch.setattr(
        "opentelemetry.conformance._checks._observed_signals",
        lambda *_: pytest.fail(f"unexpected {record} observation"),
    )
    report = _report(kind, name, OPENAI)
    assert _check(tmp_path, kind, [name], report).all() == []
    assert (
        _check(tmp_path, kind, [{"match": {"name": name}}], report).all() == []
    )
    unseen = _expectation("other", {"error.type": {"present": False}})
    assert _check(tmp_path, kind, [name, unseen], report).failures == [
        f"expected {kind}s ['other'] but they were not emitted"
    ]


def test_names_and_expectations_share_a_list(tmp_path: Path) -> None:
    scenario = _load(
        tmp_path,
        {
            "metrics": [
                "gen_ai.client.token.usage",
                _expectation(DURATION, {"error.type": {"present": False}}),
            ],
            "events": [DETAILS],
        },
    )

    assert scenario.metrics is not None
    name, expectation = scenario.metrics
    assert name == "gen_ai.client.token.usage"
    assert isinstance(expectation, SignalExpectation)
    assert expectation.match.name == DURATION
    assert expectation.attributes["error.type"].present is False
    assert scenario.events == (DETAILS,)


@pytest.mark.parametrize("signal", ["metrics", "events"])
@pytest.mark.parametrize(
    ("entry", "error"),
    [
        (1, "expected a name or a match/expect mapping, got int"),
        ({"expect": {}}, "match is required"),
        ({"match": {}}, "match.name is required"),
        ({"match": {"name": "a", "kind": "CLIENT"}}, "unknown key"),
        ({"match": {"name": "a"}, "expect": {}}, "at least one to check"),
        (
            {"match": {"name": "a"}, "expect": {"count": 1}},
            r"unknown key\(s\) \['count'\]",
        ),
        (
            {"match": {"name": "a", "attributes": {"b": "c"}}},
            "attributes need an expect",
        ),
    ],
)
def test_a_malformed_entry_is_rejected(
    tmp_path: Path, signal: str, entry: object, error: str
) -> None:
    with pytest.raises(SpecError, match=error):
        _load(tmp_path, {signal: [entry]})


@KINDS
def test_attributes_are_checked_on_the_selected_record(
    tmp_path: Path, kind: str, name: str, record: str
) -> None:
    """A value only another record carries doesn't satisfy the check."""
    report = _report(kind, name, OPENAI, BEDROCK, exports=2)
    selector = {"attributes": {"gen_ai.provider.name": "openai"}}

    right = _expectation(name, {"gen_ai.response.model": "gpt-4o"}, **selector)
    assert _check(tmp_path, kind, [right], report).all() == []

    wrong = _expectation(
        name, {"gen_ai.response.model": "nova-lite"}, **selector
    )
    assert _check(tmp_path, kind, [wrong], report).failures == [
        f"chat: name='{name}', gen_ai.provider.name='openai': "
        f"gen_ai.response.model expected 'nova-lite' on every {record}, "
        "saw ['gpt-4o', 'gpt-4o']"
    ]


@KINDS
@pytest.mark.parametrize(
    ("matcher", "failure"),
    [
        ({"present": True}, "expected on every {record}, set on 1/2"),
        ({"present": False}, "expected on no {record}, set on 1/2"),
        ({"distinct": 2}, "expected 2 distinct values, saw 1: [\"'timeout'\"]"),
        ("timeout", "expected 'timeout' on every {record}, saw [None, 'timeout']"),
    ],
)
def test_matchers_cover_every_selected_record(
    tmp_path: Path,
    kind: str,
    name: str,
    record: str,
    matcher: object,
    failure: str,
) -> None:
    report = _report(kind, name, {}, {"error.type": "timeout"})
    expectation = _expectation(name, {"error.type": matcher})

    assert _check(tmp_path, kind, [expectation], report).failures == [
        f"chat: name='{name}': error.type {failure.format(record=record)}"
    ]


@KINDS
def test_nothing_to_check_says_why(
    tmp_path: Path, kind: str, name: str, record: str
) -> None:
    expectation = _expectation(
        name,
        {"gen_ai.response.model": {"present": True}},
        attributes={"gen_ai.provider.name": "anthropic"},
    )

    def failures(report: LiveCheckReport) -> list[str]:
        return _check(tmp_path, kind, [expectation], report).failures

    assert failures(LiveCheckReport({"samples": [], "statistics": {}})) == [
        f"expected {kind}s ['{name}'] but they were not emitted"
    ]
    counted = {f"seen_registry_{kind}s": {name: 1}}
    assert failures(
        LiveCheckReport({"samples": [], "statistics": counted})
    ) == [
        f"chat: weaver kept no {record} of {kind} '{name}', "
        "so its attributes cannot be checked"
    ]
    assert failures(_report(kind, name, OPENAI, BEDROCK)) == [
        f"chat: expected a {record} matching name='{name}', "
        "gen_ai.provider.name='anthropic', saw 2 that did not match"
    ]


@KINDS
def test_a_bare_match_allows_a_signal_without_requiring_it(
    tmp_path: Path, kind: str, name: str, record: str
) -> None:
    allowed = [{"match": {"name": name}}]

    for report in (
        LiveCheckReport({"samples": [], "statistics": {}}),
        _report(kind, name, OPENAI),
    ):
        assert _check(tmp_path, kind, allowed, report).all() == []

    (finding,) = _check(
        tmp_path, kind, allowed, _report(kind, "other", OPENAI)
    ).contract_checks
    assert finding["id"] == f"contract_undeclared_{kind}"
    assert finding["signal_name"] == "other"


@KINDS
def test_a_rejected_value_does_not_satisfy_a_check(
    tmp_path: Path, kind: str, name: str, record: str
) -> None:
    report = _report(kind, name, {"server.port": "443"}, rejected="server.port")
    expectation = _expectation(name, {"server.port": "443"})

    (failure,) = _check(tmp_path, kind, [expectation], report).failures
    assert failure.endswith(
        f"on every {record}, saw ['443' (rejected by Weaver)]"
    )


@KINDS
def test_an_expected_mismatch_is_recorded_once(
    tmp_path: Path, kind: str, name: str, record: str
) -> None:
    """Handled as a span's is: kept in data.json, and stale once fixed."""
    match = {"name": name, "attributes": {"gen_ai.provider.name": "openai"}}
    violation = {
        "id": "contract_attribute_assertion_failed",
        "context": {
            "attribute_key": "gen_ai.response.model",
            "scenario": "chat",
            "match": match,
        },
        "reason": "The instrumentation reports the requested model.",
    }
    expectations = [
        {
            "match": match,
            "expect": {"attributes": {"gen_ai.response.model": "gpt-4o-mini"}},
        }
    ]

    def run(report: LiveCheckReport) -> Findings:
        return _check(
            tmp_path,
            kind,
            expectations,
            report,
            expected_violations=[violation],
        )

    found = run(_report(kind, name, OPENAI, BEDROCK, exports=2))
    assert found.all() == []
    assert len(found.contract_checks) == 1
    (tmp_path / "chat.json").write_text(
        json.dumps(
            {
                "samples": [],
                "contract_checks": {
                    "live_check_result": {"all_advice": found.contract_checks}
                },
            }
        ),
        encoding="utf-8",
    )
    assert coverage(tmp_path, load_spec(tmp_path))["findings"] == [
        {
            "id": "contract_attribute_assertion_failed",
            "message": "gen_ai.response.model expected 'gpt-4o-mini' on "
            f"every {record}, saw ['gpt-4o']",
            "signal_type": "log" if kind == "event" else kind,
            "signal_name": name,
            "context": violation["context"],
        }
    ]

    fixed = {**OPENAI, "gen_ai.response.model": "gpt-4o-mini"}
    (stale,) = run(_report(kind, name, fixed)).violations
    assert "is no longer reported, remove it" in stale
