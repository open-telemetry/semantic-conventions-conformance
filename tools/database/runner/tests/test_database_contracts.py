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
            query = query.lower()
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
    setup = ObservedSpan("connect", "CLIENT", {})
    assert not _check_spans(scenario, [write, read])
    report = Report(
        [setup, write, read], {name: 1 for name in scenario.metrics or ()}
    )
    findings = check(scenario, report)
    assert not findings.failures
    assert {
        (entry["signal_name"], entry["context"]["attribute_key"])
        for entry in findings.contract_checks
    } == {
        (name, "db.operation.name")
        for name in (set_name, get_name)
        if name.isupper()
    }
    assert _check_spans(scenario, [setup, write])
    assert _check_spans(scenario, [write, read, read])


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


@pytest.mark.parametrize(
    ("scenario", "span_specs"),
    [
        (
            "set_get",
            [
                ("SET", "SET conformance:value ?", {}),
                ("GET", "GET conformance:value", {}),
            ],
        ),
        (
            "pipeline",
            [
                (
                    "PIPELINE SET",
                    "SET conformance:pipeline:1 ?; SET conformance:pipeline:2 ?",
                    {"db.operation.batch.size": 2},
                ),
                ("GET", "GET conformance:pipeline:1", {}),
                ("GET", "GET conformance:pipeline:2", {}),
            ],
        ),
        (
            "error",
            [
                ("SET", "SET conformance:error ?", {}),
                ("LPUSH", "LPUSH conformance:error ?", {"db.response.status_code": "WRONGTYPE"}),
            ],
        ),
    ],
)
@pytest.mark.parametrize(
    ("server_address", "network_peer_address", "expected_mismatches"),
    [
        ("localhost", "127.0.0.1", set()),
        ("127.0.0.1", "127.0.0.1", {"server.address"}),
        ("localhost", "localhost", {"network.peer.address"}),
        ("127.0.0.1", "localhost", {"server.address", "network.peer.address"}),
        (None, "127.0.0.1", {"server.address"}),
        ("localhost", None, {"network.peer.address"}),
        ("localhost", "192.0.2.1", {"network.peer.address"}),
        ("localhost.localdomain", "127.0.0.1", {"server.address"}),
    ],
    ids=[
        "valid",
        "peer_copied_into_server_address",
        "host_copied_into_peer_address",
        "swapped",
        "missing_server_address",
        "missing_peer_address",
        "wrong_peer_ip",
        "wrong_server_host",
    ],
)
def test_redis_jedis_distinguishes_server_address_from_peer_ip(
    scenario: str,
    span_specs: list[tuple[str, str, dict[str, object]]],
    server_address: str | None,
    network_peer_address: str | None,
    expected_mismatches: set[str],
) -> None:
    root = Path(__file__).resolve().parents[4]
    package = load_spec(
        root / "scenarios/database/java/redis/jedis/opentelemetry-javaagent"
    )
    assert package.runner_config == {"backend": "redis", "host": "localhost"}
    spec = package.scenarios[scenario]

    spans: list[ObservedSpan] = []
    for operation, query, extra in span_specs:
        attrs: dict[str, object] = {
            "db.system.name": "redis",
            "db.operation.name": operation,
            "db.namespace": "0",
            "db.query.text": query,
            "server.port": 32802,
            **extra,
        }
        if server_address is not None:
            attrs["server.address"] = server_address
        if network_peer_address is not None:
            attrs["network.peer.address"] = network_peer_address
        spans.append(ObservedSpan(operation, "CLIENT", attrs))

    findings = check(
        spec,
        Report(spans, {name: 1 for name in spec.metrics or ()}),
        variables={"DATABASE_HOST": "localhost", "DATABASE_PORT": "32802"},
    )
    assert not findings.failures
    mismatched_keys = {
        entry["context"]["attribute_key"]
        for entry in findings.contract_checks
        if entry["id"] == "contract_attribute_mismatch"
    }
    assert mismatched_keys == expected_mismatches
    if expected_mismatches:
        assert len(findings.contract_checks) == len(span_specs) * len(
            expected_mismatches
        )
    else:
        assert findings.contract_checks == []


def test_redis_jedis_normalizes_endpoint_port_only_for_configured_localhost() -> (
    None
):
    root = Path(__file__).resolve().parents[4]
    spec = load_spec(
        root / "scenarios/database/java/redis/jedis/opentelemetry-javaagent"
    ).scenarios["error"]
    variables = {"DATABASE_HOST": "localhost", "DATABASE_PORT": "32802"}

    def run_with(name: str, server_address: str) -> str:
        spans = [
            ObservedSpan(
                "SET",
                "CLIENT",
                {
                    "db.system.name": "redis",
                    "db.operation.name": "SET",
                    "db.namespace": "0",
                    "db.query.text": "SET conformance:error ?",
                    "server.address": "localhost",
                    "network.peer.address": "127.0.0.1",
                    "server.port": 32802,
                },
            ),
            ObservedSpan(
                name,
                "CLIENT",
                {
                    "db.system.name": "redis",
                    "db.operation.name": "LPUSH",
                    "db.namespace": "0",
                    "db.query.text": "LPUSH conformance:error ?",
                    "db.response.status_code": "WRONG",
                    "server.address": server_address,
                    "network.peer.address": "127.0.0.1",
                    "server.port": 32802,
                },
            ),
        ]
        findings = check(
            spec,
            Report(spans, {"db.client.operation.duration": 1}),
            variables=variables,
        )
        return str(findings.contract_checks[0]["signal_name"])

    assert (
        run_with("LPUSH localhost:32802", "localhost")
        == "LPUSH localhost:${DATABASE_PORT}"
    )
    assert run_with("LPUSH 127.0.0.1:32802", "127.0.0.1") == (
        "LPUSH 127.0.0.1:32802"
    )
