# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Joining a `data.json` to what the registry declares."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from conformance_report import _aggregate, build, render, signal_coverage
from conftest import MODEL, write_target
from opentelemetry.conformance._report import UNCLASSIFIED

EMPTY: dict[str, Any] = {
    "spans": {},
    "events": {},
    "metrics": {},
    "entities": {},
    "findings": [],
}


def coverage_of(data: dict[str, Any]) -> dict[str, Any]:
    return {s["name"]: s for s in signal_coverage(data, MODEL)}


def test_coverage_counts_each_level_separately() -> None:
    """A level is only comparable against itself, so each is its own tally."""
    signals = coverage_of(
        {**EMPTY, "spans": {"demo.client": ["demo.required", "demo.optional"]}}
    )
    assert signals["demo.client"]["coverage"] == {
        "conditionally_required_conditional": {"emitted": 0, "declared": 1},
        "opt_in": {"emitted": 1, "declared": 1},
        "recommended": {"emitted": 0, "declared": 1},
        "required": {"emitted": 1, "declared": 2},
    }


def test_missing_is_what_was_declared_and_did_not_arrive() -> None:
    signals = coverage_of(
        {**EMPTY, "spans": {"demo.client": ["demo.required"]}}
    )
    assert signals["demo.client"]["missing"] == [
        "demo.also_required",
        "demo.conditional",
        "demo.optional",
        "demo.recommended",
    ]


def test_an_attribute_outside_the_registry_is_not_counted() -> None:
    """The signal lists it, but it has no level to be counted at."""
    signals = coverage_of(
        {**EMPTY, "spans": {"demo.client": ["demo.required", "made.up"]}}
    )
    assert signals["demo.client"]["coverage"]["required"] == {
        "emitted": 1,
        "declared": 2,
    }


def test_a_signal_the_registry_does_not_declare_has_no_denominator() -> None:
    """Null, not zero: "unknown coverage" is not "no coverage"."""
    signals = coverage_of({**EMPTY, "spans": {"mystery.client": ["a"]}})
    assert signals["mystery.client"]["declared"] is None
    assert "coverage" not in signals["mystery.client"]


@pytest.mark.usefixtures("one_domain")
def test_unclassified_spans_are_listed_and_not_scored(tmp_path: Path) -> None:
    reports = []
    for unclassified in ({}, {UNCLASSIFIED: ["acme.tier"]}):
        spans = {"demo.client": ["demo.required"], **unclassified}
        write_target(
            tmp_path,
            "demo/python/demo/opentelemetry-demo",
            data={**EMPTY, "spans": spans},
        )
        reports.append(build(tmp_path))
    before, after = reports
    assert after["registry"] == before["registry"]

    (old,), (new,) = before["targets"], after["targets"]
    assert new["summary"] == old["summary"]
    assert [s for s in new["signals"] if s not in old["signals"]] == [
        {
            "type": "span",
            "name": UNCLASSIFIED,
            "emitted": ["acme.tier"],
            "declared": None,
        }
    ]


def test_spans_carry_the_identity_the_explorer_keys_on() -> None:
    """Span kind plus the attribute set, which is how it diffs telemetry."""
    signals = coverage_of(
        {**EMPTY, "spans": {"demo.client": ["demo.required"]}}
    )
    assert signals["demo.client"]["identity"] == {
        "span_kind": "client",
        "attributes": ["demo.required"],
    }


def test_a_metric_is_keyed_by_name_alone() -> None:
    """No identity block at all: an attribute set would split one metric.

    The explorer keys a metric by name, so two observations under one name are
    one metric there, however differently they were attributed.
    """
    signals = coverage_of({**EMPTY, "metrics": {"demo.duration": []}})
    assert "identity" not in signals["demo.duration"]
    assert signals["demo.duration"]["name"] == "demo.duration"


def test_the_summary_sums_only_the_scored_levels() -> None:
    """Conditional and opt-in are reported, never scored. See the README."""
    signals = signal_coverage(
        {
            **EMPTY,
            "spans": {"demo.client": ["demo.required"]},
            "metrics": {"demo.duration": ["demo.recommended"]},
        },
        MODEL,
    )
    assert _aggregate._summary(signals) == {
        "required": {"emitted": 1, "declared": 3},
        "recommended": {"emitted": 1, "declared": 2},
        "findings": 0,
    }


def test_opt_ins_do_not_reduce_scored_coverage() -> None:
    signals = signal_coverage(
        {
            "spans": {
                "demo.client": [
                    "demo.required",
                    "demo.also_required",
                    "demo.recommended",
                ]
            }
        },
        MODEL,
    )
    summary = _aggregate._summary(signals)
    for level in _aggregate.SCORED_LEVELS:
        assert summary[level]["emitted"] == summary[level]["declared"] > 0
    assert signals[0]["coverage"]["opt_in"] == {"emitted": 0, "declared": 1}


@pytest.mark.usefixtures("one_domain")
def test_database_metadata_preserves_backend_and_instrumentation(
    tmp_path: Path,
) -> None:
    write_target(
        tmp_path,
        "database/java/mariadb/jdbc/opentelemetry-javaagent",
        library="jdbc",
        instrumentation="io.opentelemetry.javaagent",
    )
    (target,) = build(tmp_path)["targets"]
    assert target["backend"] == "mariadb"
    assert target["label"] == "opentelemetry-javaagent"
    assert target["instrumented_library"] == "jdbc"
    assert target["instrumentation_library"] == "io.opentelemetry.javaagent"


def test_the_registry_slice_holds_only_what_was_referenced() -> None:
    """The registries declare thousands of signals. These touch a handful."""
    referenced = _aggregate._referenced(
        MODEL, [{**EMPTY, "spans": {"demo.client": []}}]
    )
    assert list(referenced["spans"]) == ["demo.client"]
    assert referenced["metrics"] == {}
    assert referenced["events"] == {}


def test_rendering_sorts_keys_and_ends_in_a_newline() -> None:
    """A rebuild is compared byte-for-byte, so order cannot wobble."""
    rendered = render({"b": [2, 1], "a": {"z": 1, "y": 2}})
    assert rendered.startswith('{\n  "a"')
    assert rendered.endswith("\n")
    # Sequences keep the order the report gave them; only keys are sorted.
    assert '"b": [\n    2,\n    1\n  ]' in rendered


def test_an_empty_checkout_says_so(tmp_path: Path) -> None:
    (tmp_path / "scenarios").mkdir()
    with pytest.raises(RuntimeError, match="no conformance directories"):
        build(tmp_path)


@pytest.mark.usefixtures("one_domain")
def test_a_target_with_no_runner_is_a_failure_not_an_empty_score(
    tmp_path: Path,
) -> None:
    """Publishing it would read as declaring nothing, not as unmeasured."""
    write_target(tmp_path, "demo/python/demo/opentelemetry-demo", runner=None)
    with pytest.raises(RuntimeError, match="declares no `runner:`") as raised:
        build(tmp_path)
    assert "demo/python/demo/opentelemetry-demo" in str(raised.value)


@pytest.mark.usefixtures("one_domain")
def test_findings_pass_through_verbatim(tmp_path: Path) -> None:
    """The report must not reinterpret a finding. Weaver already decided."""
    finding = {
        "id": "unit_mismatch",
        "message": "Unit should be '{token}', but found 'token'.",
        "signal_type": "metric",
        "signal_name": "demo.duration",
        "context": {"expected": "{token}", "unit": "token"},
    }
    write_target(
        tmp_path,
        "demo/python/demo/opentelemetry-demo",
        data={**EMPTY, "findings": [finding]},
    )
    (target,) = build(tmp_path)["targets"]
    assert target["findings"] == [finding]
    assert target["summary"]["findings"] == 1
