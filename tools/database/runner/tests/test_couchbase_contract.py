# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Couchbase Java-agent package and generic database expectations."""

from dataclasses import replace
from pathlib import Path

import pytest

from opentelemetry.conformance import load_spec
from opentelemetry.conformance._checks import check
from opentelemetry.test.weaver_live_check import LiveCheckReport

_DATABASE = Path(__file__).parents[4] / "scenarios" / "database"


def test_couchbase_contract_checks_registered_system_without_scope() -> None:
    spec = load_spec(
        _DATABASE / "java" / "couchbase" / "java-client" / "opentelemetry-javaagent"
    )
    assert spec.runner_config == {"backend": "couchbase"}
    assert spec.env["OTEL_SEMCONV_STABILITY_OPT_IN"] == "database"
    assert spec.env["OTEL_INSTRUMENTATION_COMMON_V3_PREVIEW"] == "true"
    scenario = spec.scenarios["kv"]
    assert scenario.metrics == ()
    assert scenario.events == ()
    assert scenario.spans is not None
    assert {span.match.name for span in scenario.spans} == {
        "get _default",
        "upsert _default",
    }
    for span in scenario.spans:
        assert span.match.kind == "CLIENT"
        assert span.semantic_conventions["db.system.name"].equals == "couchbase"


@pytest.mark.parametrize("operation", ["upsert", "get"])
@pytest.mark.parametrize("state", ["missing", "incorrect", "conformant"])
def test_native_couchbase_semantics(operation: str, state: str) -> None:
    root = _DATABASE / "java" / "couchbase" / "java-client"
    native = load_spec(root / "native")
    agent = load_spec(root / "opentelemetry-javaagent")
    assert "OTEL_SEMCONV_STABILITY_OPT_IN" not in native.env
    spans = native.scenarios["kv"].spans
    agent_spans = agent.scenarios["kv"].spans
    assert spans is not None and agent_spans is not None
    assert all(span.instrumentation_scope is None for span in spans)
    span = next(span for span in spans if span.match.name == operation)
    agent_span = next(
        span for span in agent_spans if span.match.name == f"{operation} _default"
    )
    assert span.semantic_conventions == agent_span.semantic_conventions
    expected = {
        "db.system.name": "couchbase",
        "db.namespace": "conformance",
        "db.collection.name": "_default",
        "db.operation.name": operation,
        "server.address": "127.0.0.1",
    }
    assert {key: value.equals for key, value in span.semantic_conventions.items()} == expected
    attributes = {
        "db.system": "couchbase",
        "db.couchbase.service": "kv",
        "db.name": "conformance",
        "db.couchbase.scope": "_default",
        "db.couchbase.collection": "_default",
        "db.couchbase.document_id": "conformance:kv",
        "db.operation": operation,
        "db.couchbase.retries": 0,
    }
    if state != "missing":
        attributes.update(
            expected if state == "conformant" else dict.fromkeys(expected, "wrong")
        )
    report = LiveCheckReport(
        {
            "samples": [
                {
                    "span": {
                        "name": operation,
                        "kind": "CLIENT",
                        "attributes": [
                            {"name": key, "value": value}
                            for key, value in attributes.items()
                        ],
                    }
                }
            ],
            "statistics": {},
        }
    )
    scenario = replace(native.scenarios["kv"], spans=(span,), metrics=None, events=None)
    findings = check(scenario, report)
    assert not findings.failures
    assert {
        finding["context"]["attribute_key"] for finding in findings.contract_checks
    } == (set() if state == "conformant" else set(expected))
