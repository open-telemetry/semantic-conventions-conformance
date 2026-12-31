# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Native workload expectations stay separate from semantic conformance."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from database_conformance import classify_span
from opentelemetry.conformance import load_spec
from opentelemetry.conformance._checks import (
    ObservedSpan,
    _check_spans,
    _undeclared_spans,
    check,
)
from opentelemetry.conformance._spec import ScenarioSpec


class Report(dict[str, Any]):
    def __init__(
        self, spans: list[ObservedSpan], sdk_metrics: dict[str, int]
    ) -> None:
        super().__init__(
            samples=[
                {
                    "span": {
                        "name": span.name,
                        "kind": span.kind,
                        "attributes": [
                            {"name": name, "value": value}
                            for name, value in span.attributes.items()
                        ],
                    }
                }
                for span in spans
            ],
            statistics={"seen_non_registry_metrics": sdk_metrics},
        )
        self.violations = [
            {
                "id": "deprecated_attribute",
                "message": "Legacy HBase attributes",
            }
        ]


def assert_undeclared_span(
    scenario: ScenarioSpec,
    workload: list[ObservedSpan],
    extra: ObservedSpan,
) -> None:
    findings = check(
        scenario,
        Report(
            [*workload, extra],
            {name: 1 for name in scenario.metrics or ()},
        ),
    )
    assert not findings.failures
    assert [
        entry["signal_name"]
        for entry in findings.contract_checks
        if entry["id"] == "contract_undeclared_span"
    ] == [extra.name]


def native_redis_command(operation: str) -> ObservedSpan:
    # Match the Command spans in the saved native Vert.x reports.
    return ObservedSpan(
        "Command",
        "CLIENT",
        {
            "db.operation.name": operation.lower(),
            "db.system": "redis",
            "db.namespace": "0",
            "server.address": "127.0.0.1",
            "network.peer.address": "127.0.0.1",
            "server.port": "16379",
            "network.peer.port": "16379",
            "peer.address": "127.0.0.1:16379",
            "span.kind": "client",
        },
    )


@pytest.mark.parametrize(
    ("mode", "set_name", "get_name"),
    [
        ("native", "set", "get"),
        ("opentelemetry-javaagent", "set", "get"),
        ("opentelemetry-javaagent", "SET", "GET"),
    ],
)
def test_vertx_redis_requires_workload_but_not_connection_spans(
    mode: str, set_name: str, get_name: str
) -> None:
    root = Path(__file__).resolve().parents[4]
    scenario = load_spec(
        root / "scenarios/database/java/redis/vertx" / mode
    ).scenarios["set_get"]

    def command(operation: str, query: str) -> ObservedSpan:
        if mode == "native":
            return native_redis_command(operation)
        return ObservedSpan(
            operation,
            "CLIENT",
            {
                "db.operation.name": operation,
                "db.query.text": query,
                "db.system.name": "redis",
                "db.namespace": "0",
                "server.address": "127.0.0.1",
                "network.peer.address": "127.0.0.1",
                "server.port": 6379,
            },
        )

    write = command(set_name, "SET conformance:value ?")
    read = command(get_name, "GET conformance:value")
    setup = [command(name, name) for name in ("HELLO", "CLIENT", "SELECT")]
    assert not _check_spans(scenario, [write, read])
    setup_spans = setup if mode == "opentelemetry-javaagent" else []
    report = Report(
        [*setup_spans, write, read],
        {name: 1 for name in scenario.metrics or ()},
    )
    findings = check(scenario, report)
    assert not findings.failures
    assert {
        (entry["signal_name"], entry["context"]["attribute_key"])
        for entry in findings.contract_checks
        if entry["id"] != "contract_undeclared_span"
    } == (
        {("Command", key) for key in ("db.system.name", "db.query.text")}
        if mode == "native"
        else {
            (name, "db.operation.name")
            for name in (set_name, get_name)
            if name.isupper()
        }
    )
    assert _check_spans(scenario, [*setup_spans, write])
    assert _check_spans(scenario, [*setup_spans, read])
    assert _check_spans(scenario, [write, write, read])
    assert _check_spans(scenario, [write, read, read])
    assert_undeclared_span(scenario, [write, read], command("PING", "PING"))
    postgres_select = ObservedSpan(
        "SELECT",
        "CLIENT",
        {"db.system.name": "postgresql", "db.operation.name": "SELECT"},
    )
    assert_undeclared_span(scenario, [write, read], postgres_select)
    for span in setup:
        assert_undeclared_span(scenario, [write, read], span)


@pytest.mark.parametrize("mode", ["native", "opentelemetry-javaagent"])
@pytest.mark.parametrize("workload", ["pipeline", "error"])
@pytest.mark.parametrize("with_setup", [False, True])
def test_vertx_redis_other_workloads_flag_undeclared_commands(
    mode: str, workload: str, with_setup: bool
) -> None:
    root = Path(__file__).resolve().parents[4]
    scenario = load_spec(
        root / "scenarios/database/java/redis/vertx" / mode
    ).scenarios[workload]

    def command(operation: str, query: str) -> ObservedSpan:
        if mode == "native":
            return native_redis_command(operation)
        # The Java agent reports operation names in uppercase.
        operation = operation.upper()
        return ObservedSpan(
            operation,
            "CLIENT",
            {
                "db.system.name": "redis",
                "db.operation.name": operation,
                "db.query.text": query,
                "db.namespace": "0",
                "server.address": "127.0.0.1",
                "server.port": 6379,
                **(
                    {
                        "error.type": "io.vertx.redis.client.impl.types.ErrorType"
                    }
                    if operation == "LPUSH"
                    else {}
                ),
                **(
                    {"db.operation.batch.size": 2}
                    if operation == "PIPELINE SET"
                    else {}
                ),
            },
        )

    if workload == "pipeline":
        spans = [
            command(
                "batch" if mode == "native" else "PIPELINE SET",
                "SET conformance:pipeline:1 ?; SET conformance:pipeline:2 ?",
            ),
            command("get", "GET conformance:pipeline:1"),
            command("get", "GET conformance:pipeline:2"),
        ]
    else:
        spans = [
            command("set", "SET conformance:error ?"),
            command("lpush", "LPUSH conformance:error ?"),
        ]
    setup = (
        [command(name, name) for name in ("HELLO", "CLIENT", "SELECT")]
        if with_setup
        else []
    )
    postgres_select = ObservedSpan(
        "SELECT",
        "CLIENT",
        {"db.system.name": "postgresql", "db.operation.name": "SELECT"},
    )
    assert_undeclared_span(scenario, spans, postgres_select)
    for span in setup:
        assert_undeclared_span(scenario, spans, span)
    assert not _check_spans(scenario, [*setup, *spans])
    assert {
        entry["signal_name"]
        for entry in _undeclared_spans(scenario, [*setup, *spans])
    } == {span.name for span in setup}
    assert_undeclared_span(scenario, spans, command("PING", "PING"))
    if mode == "opentelemetry-javaagent" and workload == "pipeline":
        # Keep two GETs, but read only one key. A total-count check would pass.
        for read in spans[1:]:
            failures = _check_spans(scenario, [*setup, spans[0], read, read])
            assert len(failures) == 2
            assert any("saw 0" in failure for failure in failures)
            assert any("saw 2" in failure for failure in failures)
    for index, span in enumerate(spans):
        assert _check_spans(
            scenario, [*setup, *spans[:index], *spans[index + 1 :]]
        )
        assert _check_spans(scenario, [*setup, *spans, span])


@pytest.mark.parametrize(
    ("scenario", "operation"),
    [
        ("get", "GET"),
        ("put", "PUT"),
        ("scan", "SCAN"),
        ("batch", "BATCH"),
        ("error", "GET"),
    ],
)
@pytest.mark.parametrize(
    ("overrides", "kind", "count", "valid"),
    [
        ({}, "CLIENT", 1, True),
        ({}, "CLIENT", 0, False),
        ({}, "CLIENT", 2, False),
        ({}, "INTERNAL", 1, False),
        ({"db.system": "other"}, "CLIENT", 1, False),
        ({"db.operation": "OTHER"}, "CLIENT", 1, False),
        ({"db.hbase.table": "hbase:meta"}, "CLIENT", 1, False),
        ({"db.name": "other"}, "CLIENT", 1, False),
        ({"db.connection_string": "127.0.0.1:2181"}, "CLIENT", 1, False),
    ],
)
@pytest.mark.parametrize(
    "sdk_metrics",
    [
        {},
        {"queueSize": 1, "processedSpans": 1, "otlp.exporter.exported": 1},
    ],
)
def test_hbase_contract_requires_the_native_workload_span(
    scenario: str,
    operation: str,
    overrides: dict[str, object],
    kind: str,
    count: int,
    valid: bool,
    sdk_metrics: dict[str, int],
) -> None:
    root = Path(__file__).resolve().parents[4]
    spec = load_spec(
        root / "scenarios/database/java/hbase/hbase-client/native"
    ).scenarios[scenario]
    table = (
        "conformance:missing" if scenario == "error" else "conformance:items"
    )
    attributes: dict[str, object] = {
        "db.system": "hbase",
        "db.operation": operation,
        "db.hbase.table": table,
        "db.name": "conformance",
        "db.connection_string": "127.0.0.1:16000",
        **overrides,
    }
    if scenario == "batch":
        attributes["db.hbase.container_operations"] = ["PUT"]
    spans = [
        *[
            ObservedSpan(f"{operation} {table}", kind, attributes)
            for _ in range(count)
        ],
        ObservedSpan(
            "SCAN hbase:meta",
            "CLIENT",
            {
                "db.system": "hbase",
                "db.operation": "SCAN",
                "db.hbase.table": "hbase:meta",
            },
        ),
        ObservedSpan(
            "hbase.pb.ClientService/Scan",
            "CLIENT",
            {"rpc.system": "HBASE_RPC", "rpc.method": "Scan"},
        ),
        ObservedSpan("AsyncConnection.close", "INTERNAL", {}),
    ]

    findings = check(spec, Report(spans, sdk_metrics))
    assert (not findings.failures) is valid
    assert [
        finding
        for finding in findings.violations
        if not finding.startswith(
            ("[contract_attribute_mismatch]", "[contract_undeclared_span]")
        )
    ] == ["[deprecated_attribute] Legacy HBase attributes"]
    if any(
        check["id"] == "contract_attribute_mismatch"
        for check in findings.contract_checks
    ):
        assert scenario == "batch"
    assert classify_span(f"{operation} {table}", kind, attributes) == (
        {"hbase.client.operation"}
        if kind == "CLIENT" and attributes["db.system"] == "hbase"
        else set()
    )


@pytest.mark.parametrize("operations", [[], ["GET"], ["PUT", "GET"]])
def test_hbase_batch_requires_native_put_operations(
    operations: list[str],
) -> None:
    root = Path(__file__).resolve().parents[4]
    spec = load_spec(
        root / "scenarios/database/java/hbase/hbase-client/native"
    ).scenarios["batch"]
    assert _check_spans(
        spec,
        [
            ObservedSpan(
                "BATCH conformance:items",
                "CLIENT",
                {
                    "db.system": "hbase",
                    "db.operation": "BATCH",
                    "db.hbase.table": "conformance:items",
                    "db.name": "conformance",
                    "db.connection_string": "127.0.0.1:16000",
                    "db.hbase.container_operations": operations,
                },
            )
        ],
    )


def test_hbase_contract_reports_unrelated_client_spans() -> None:
    root = Path(__file__).resolve().parents[4]
    spec = load_spec(
        root / "scenarios/database/java/hbase/hbase-client/native"
    ).scenarios["get"]
    spans = [
        ObservedSpan(
            "GET conformance:items",
            "CLIENT",
            {
                "db.system": "hbase",
                "db.operation": "GET",
                "db.hbase.table": "conformance:items",
                "db.name": "conformance",
                "db.connection_string": "127.0.0.1:16000",
            },
        ),
        ObservedSpan("unrelated", "CLIENT", {}),
    ]
    assert not _check_spans(spec, spans)
    assert [
        finding["signal_name"] for finding in _undeclared_spans(spec, spans)
    ] == ["unrelated"]


def test_hbase_native_package_keeps_emission_checks_without_waivers_or_agent() -> (
    None
):
    root = Path(__file__).resolve().parents[4]
    spec = load_spec(
        root / "scenarios/database/java/hbase/hbase-client/native"
    )
    assert spec.runner_config == {"backend": "hbase"}
    assert spec.instrumentation_library == "org.apache.hbase:hbase-client"
    assert spec.setup == (
        "otel-conformance-java",
        "prepare",
        "shared:hbase:hbase-client:native",
    )
    assert set(spec.scenarios) == {"get", "put", "scan", "batch", "error"}
    for name, scenario in spec.scenarios.items():
        assert scenario.run == (
            "otel-conformance-java",
            "run",
            "shared:hbase:hbase-client:native",
            "HbaseNativeScenario",
            name,
        )
        assert not scenario.expected_violations
        assert scenario.metrics == ()
        assert scenario.events == ()
        assert scenario.spans is not None
        assert all(
            expectation.match.type is None for expectation in scenario.spans
        )
        assert scenario.spans[0].count == 1
        assert _check_spans(scenario, [])
