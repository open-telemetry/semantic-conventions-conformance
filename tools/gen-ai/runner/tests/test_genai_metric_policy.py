# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""GenAI histogram explicit bucket boundary advice policy."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from genai_conformance import DOMAIN
from opentelemetry.conformance import check_weaver, coverage_model_for

_FINDING_ID = "genai_histogram_bucket_boundaries"
_SDK_DEFAULT_BOUNDS = [
    0.0,
    5.0,
    10.0,
    25.0,
    50.0,
    75.0,
    100.0,
    250.0,
    500.0,
    750.0,
    1000.0,
    2500.0,
    5000.0,
    7500.0,
    10000.0,
]
_LEGACY_DURATION_BOUNDS = [
    0.01,
    0.02,
    0.04,
    0.08,
    0.16,
    0.32,
    0.64,
    1.28,
    2.56,
    5.12,
    10.24,
    20.48,
    40.96,
    81.92,
]


def _histogram(
    name: str,
    unit: str,
    bounds: list[float] | None,
) -> dict[str, Any]:
    point: dict[str, Any] = {"attributes": [], "count": 1, "sum": 0.5}
    if bounds is not None:
        point["explicit_bounds"] = bounds
        point["bucket_counts"] = [1, *([0] * len(bounds))]
    return {
        "metric": {
            "name": name,
            "instrument": "histogram",
            "unit": unit,
            "data_points": [point],
        }
    }


def _live_check(
    root: Path,
    registry: Path,
    policies: tuple[str, ...],
    advice_data: str,
    samples: list[dict[str, Any]],
) -> list[list[dict[str, Any]]]:
    input_path = root / "input.json"
    report_dir = root / "report"
    input_path.write_text(json.dumps(samples), encoding="utf-8")

    cmd = [
        "weaver",
        "registry",
        "live-check",
        "--quiet",
        "--v2",
        "--search-all-attributes",
        "--registry",
        str(registry),
        "--input-source",
        str(input_path),
        "--advice-data",
        advice_data,
        "--format",
        "json",
        "--fail-on",
        "none",
        "--no-stream",
        "--output",
        str(report_dir),
    ]
    for policy in policies:
        cmd.extend(["--advice-policies", policy])

    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stderr

    report = json.loads(
        (report_dir / "live_check.json").read_text(encoding="utf-8")
    )
    return [
        [
            advice
            for advice in metric.get("live_check_result", {}).get(
                "all_advice", []
            )
            if advice["id"] == _FINDING_ID
        ]
        for sample in report["samples"]
        if (metric := sample.get("metric")) is not None
    ]


@pytest.fixture(scope="module")
def metric_advice(
    tmp_path_factory: pytest.TempPathFactory,
) -> tuple[list[float | int], list[list[dict[str, Any]]]]:
    check_weaver()
    registry = DOMAIN.registry
    model_path = coverage_model_for(registry, pin=DOMAIN._pin)
    defaults = DOMAIN.weaver_defaults(registry, model_path)
    assert defaults.advice_data is not None

    model = DOMAIN.coverage_model
    expected: list[float | int] = model["metrics"][
        "gen_ai.client.operation.duration"
    ]["explicit_bucket_boundaries"]
    # OTLP carries explicit_bounds as doubles, so whole-number bounds like 1
    # arrive as 1.0 while the registry writes 1.
    matching_floats = [float(bound) for bound in expected]

    without_advisory = next(
        name
        for name, entry in sorted(model["metrics"].items())
        if "explicit_bucket_boundaries" not in entry
    )

    samples = [
        _histogram("gen_ai.client.operation.duration", "s", matching_floats),
        _histogram(
            "gen_ai.client.operation.duration", "s", _SDK_DEFAULT_BOUNDS
        ),
        _histogram(
            "gen_ai.client.operation.duration", "s", _LEGACY_DURATION_BOUNDS
        ),
        _histogram("gen_ai.client.operation.duration", "s", []),
        # Weaver's JSON input parses untagged DataPoints with `count` as
        # HistogramDataPoint (defaulting `explicit_bounds` to []), so use a
        # number data point to exercise a point without `explicit_bounds`
        # (like an OTLP exponential histogram).
        {
            "metric": {
                "name": "gen_ai.client.operation.duration",
                "instrument": "histogram",
                "unit": "s",
                "data_points": [{"attributes": [], "value": 1}],
            }
        },
        {
            "metric": {
                "name": "gen_ai.client.operation.duration",
                "instrument": "counter",
                "unit": "s",
                "data_points": [
                    {
                        "attributes": [],
                        "count": 1,
                        "sum": 0.5,
                        "explicit_bounds": _SDK_DEFAULT_BOUNDS,
                        "bucket_counts": [
                            1,
                            *([0] * len(_SDK_DEFAULT_BOUNDS)),
                        ],
                    }
                ],
            }
        },
        _histogram(without_advisory, "1", _SDK_DEFAULT_BOUNDS),
        _histogram("custom.unregistered.duration", "s", _SDK_DEFAULT_BOUNDS),
    ]
    # Load the full policy directories so helper-name collisions across
    # `package live_check_advice` fail here.
    advice = _live_check(
        tmp_path_factory.mktemp("genai-metric-policy"),
        registry,
        defaults.policies,
        defaults.advice_data,
        samples,
    )
    return expected, advice


def test_matching_float_bounds_pass(
    metric_advice: tuple[list[float | int], list[list[dict[str, Any]]]],
) -> None:
    _, advice = metric_advice
    assert advice[0] == []


def test_mismatched_and_empty_bounds_are_flagged(
    metric_advice: tuple[list[float | int], list[list[dict[str, Any]]]],
) -> None:
    expected, advice = metric_advice
    (sdk_default,) = advice[1]
    assert sdk_default["level"] == "violation"
    assert sdk_default["signal_type"] == "metric"
    assert sdk_default["signal_name"] == "gen_ai.client.operation.duration"
    assert sdk_default["context"]["metric"] == (
        "gen_ai.client.operation.duration"
    )
    assert sdk_default["context"]["actual"] == _SDK_DEFAULT_BOUNDS
    assert sdk_default["context"]["expected"] == expected
    actual_json = json.dumps(
        sdk_default["context"]["actual"], separators=(",", ":")
    )
    expected_json = json.dumps(
        sdk_default["context"]["expected"], separators=(",", ":")
    )
    assert sdk_default["message"] == (
        "Histogram 'gen_ai.client.operation.duration' has explicit bucket "
        f"boundaries {actual_json}; expected {expected_json}."
    )

    (legacy,) = advice[2]
    assert legacy["context"]["actual"] == _LEGACY_DURATION_BOUNDS

    (empty,) = advice[3]
    assert empty["context"]["actual"] == []


def test_points_without_explicit_bounds_and_other_metrics_are_skipped(
    metric_advice: tuple[list[float | int], list[list[dict[str, Any]]]],
) -> None:
    _, advice = metric_advice
    # Exponential histogram (no explicit_bounds), counter, metric without
    # advisory, and unregistered metric.
    assert advice[4:] == [[], [], [], []]
