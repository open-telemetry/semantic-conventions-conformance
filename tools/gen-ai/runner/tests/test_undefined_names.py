# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Which names the registry doesn't define are findings.

The GenAI registry depends on the core one, so this covers a namespace the
registry declares itself and one only its dependency has.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from genai_conformance import DOMAIN
from opentelemetry.conformance import check_weaver
from opentelemetry.conformance._report import collect_findings

_JAVA_CONFIG = Path(__file__).parents[3] / "java/weaver.toml"

_ATTRIBUTES = (
    "gen_ai.request.model",
    "gen_ai.made_up",
    "gen_ai.usage.made_up",
    "db.made_up",
    "acme.tier",
    "gen_aided.tier",
    "tier",
)


def _attributes() -> list[dict[str, Any]]:
    return [{"name": name, "value": "x"} for name in _ATTRIBUTES]


def _metric(name: str) -> dict[str, Any]:
    return {
        "metric": {
            "name": name,
            "instrument": "gauge",
            "unit": "1",
            "data_points": [{"attributes": [], "value": 1}],
        }
    }


def _event(name: str) -> dict[str, Any]:
    return {"log": {"event_name": name, "attributes": []}}


_SAMPLES = [
    {"span": {"name": "chat", "kind": "client", "attributes": _attributes()}},
    {"resource": {"attributes": _attributes()}},
    _metric("gen_ai.made_up.duration"),
    _metric("acme.duration"),
    _event("gen_ai.made_up.message"),
    _event("acme.done"),
]


@pytest.fixture(scope="module", params=["defaults", "java"])
def findings(
    request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory
) -> set[tuple[str, str, str]]:
    check_weaver()
    defaults = DOMAIN.weaver_defaults()
    config = defaults.config if request.param == "defaults" else _JAVA_CONFIG
    root = tmp_path_factory.mktemp("undefined-names")
    (root / "input.json").write_text(json.dumps(_SAMPLES), encoding="utf-8")
    result = subprocess.run(
        [
            "weaver",
            "registry",
            "live-check",
            "--quiet",
            "--v2",
            "--search-all-attributes",
            "--config",
            str(config),
            "--registry",
            defaults.registry,
            "--input-source",
            str(root / "input.json"),
            "--advice-policies",
            defaults.policies[0],
            "--format",
            "json",
            "--fail-on",
            "none",
            "--no-stream",
            "--output",
            str(root / "report"),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(
        (root / "report/live_check.json").read_text(encoding="utf-8")
    )
    return {
        (finding.signal_type, finding.id, finding.message)
        for finding in collect_findings(report)
    }


def test_only_undefined_names_in_a_registry_namespace_are_findings(
    findings: set[tuple[str, str, str]],
) -> None:
    def message(name: str, namespace: str) -> str:
        return (
            f"'{name}' is in the '{namespace}' namespace, but the registry "
            "doesn't define it."
        )

    attributes = {
        message("gen_ai.made_up", "gen_ai"),
        message("gen_ai.usage.made_up", "gen_ai"),
        message("db.made_up", "db"),
    }
    assert findings == {
        (signal_type, "extends_namespace", said)
        for signal_type, messages in {
            "span": attributes,
            "resource": attributes,
            "metric": {message("gen_ai.made_up.duration", "gen_ai")},
            "log": {message("gen_ai.made_up.message", "gen_ai")},
        }.items()
        for said in messages
    }
