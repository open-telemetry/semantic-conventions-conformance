# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Couchbase Java-agent package and generic database expectations."""

from pathlib import Path

from opentelemetry.conformance import load_spec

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
