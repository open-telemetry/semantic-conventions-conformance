# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Shared histogram explicit bucket boundary advice policy."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from opentelemetry.conformance import check_weaver
from opentelemetry.conformance._domain import _RUNNER_POLICIES

_FINDING_ID = "histogram_bucket_boundaries"
_EXPECTED_BOUNDS: list[float | int] = [0.01, 0.1, 1, 10]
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
_LEGACY_DURATION_BOUNDS = [0.01, 0.02, 0.04, 0.08]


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
        "--advice-policies",
        str(_RUNNER_POLICIES),
        "--format",
        "json",
        "--fail-on",
        "none",
        "--no-stream",
        "--output",
        str(report_dir),
    ]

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
) -> list[list[dict[str, Any]]]:
    check_weaver()
    root = tmp_path_factory.mktemp("metric-policy")
    registry = root / "registry"
    registry.mkdir()
    (registry / "manifest.yaml").write_text(
        "name: demo\nschema_url: https://example.com/schemas/1.0.0\n",
        encoding="utf-8",
    )
    (registry / "metrics.yaml").write_text(
        """\
file_format: definition/2
metrics:
  - name: demo.operation.duration
    instrument: histogram
    unit: s
    brief: Duration with bucket advisory.
    stability: development
    annotations:
      code_generation:
        explicit_bucket_boundaries: [0.01, 0.1, 1, 10]
  - name: demo.payload.size
    instrument: histogram
    unit: By
    brief: Histogram without bucket advisory.
    stability: development
""",
        encoding="utf-8",
    )

    # OTLP carries explicit_bounds as doubles, so whole-number bounds like 1
    # arrive as 1.0 while the registry writes 1.
    matching_floats = [float(bound) for bound in _EXPECTED_BOUNDS]

    samples = [
        _histogram("demo.operation.duration", "s", matching_floats),
        _histogram("demo.operation.duration", "s", _SDK_DEFAULT_BOUNDS),
        _histogram("demo.operation.duration", "s", _LEGACY_DURATION_BOUNDS),
        _histogram("demo.operation.duration", "s", []),
        # Weaver's JSON input parses untagged DataPoints with `count` as
        # HistogramDataPoint (defaulting `explicit_bounds` to []), so use a
        # number data point to exercise a point without `explicit_bounds`
        # (like an OTLP exponential histogram).
        {
            "metric": {
                "name": "demo.operation.duration",
                "instrument": "histogram",
                "unit": "s",
                "data_points": [{"attributes": [], "value": 1}],
            }
        },
        {
            "metric": {
                "name": "demo.operation.duration",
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
        _histogram("demo.payload.size", "By", _SDK_DEFAULT_BOUNDS),
        _histogram("custom.unregistered.duration", "s", _SDK_DEFAULT_BOUNDS),
    ]
    return _live_check(root, registry, samples)


def test_matching_float_bounds_pass(
    metric_advice: list[list[dict[str, Any]]],
) -> None:
    assert metric_advice[0] == []


def test_mismatched_and_empty_bounds_are_flagged(
    metric_advice: list[list[dict[str, Any]]],
) -> None:
    (sdk_default,) = metric_advice[1]
    assert sdk_default["level"] == "violation"
    assert sdk_default["signal_type"] == "metric"
    assert sdk_default["signal_name"] == "demo.operation.duration"
    assert sdk_default["context"]["metric"] == "demo.operation.duration"
    assert sdk_default["context"]["actual"] == _SDK_DEFAULT_BOUNDS
    assert sdk_default["context"]["expected"] == _EXPECTED_BOUNDS
    actual_json = json.dumps(
        sdk_default["context"]["actual"], separators=(",", ":")
    )
    expected_json = json.dumps(
        sdk_default["context"]["expected"], separators=(",", ":")
    )
    assert sdk_default["message"] == (
        "Histogram 'demo.operation.duration' has explicit bucket "
        f"boundaries {actual_json}; expected {expected_json}."
    )

    (legacy,) = metric_advice[2]
    assert legacy["context"]["actual"] == _LEGACY_DURATION_BOUNDS

    (empty,) = metric_advice[3]
    assert empty["context"]["actual"] == []


def test_points_without_explicit_bounds_and_other_metrics_are_skipped(
    metric_advice: list[list[dict[str, Any]]],
) -> None:
    # Exponential histogram (no explicit_bounds), counter, metric without
    # advisory, and unregistered metric.
    assert metric_advice[4:] == [[], [], [], []]
