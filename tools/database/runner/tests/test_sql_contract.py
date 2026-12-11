# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Combined SQL contracts agree with the runner and JDBC packages."""

from pathlib import Path

import yaml

from database_conformance import _BACKEND_REGISTRY
from opentelemetry.conformance import load_spec

_REPOSITORY = Path(__file__).parents[4]
_CONTRACTS = Path(__file__).parents[2] / "sql-test-client" / "contracts"
_SCENARIO_PACKAGES = _REPOSITORY / "scenarios" / "database"


def _contracts() -> list[tuple[Path, dict[str, object]]]:
    paths = sorted(_CONTRACTS.glob("*.yaml"))
    assert paths
    return [
        (path, yaml.safe_load(path.read_text(encoding="utf-8")))
        for path in paths
    ]


def _jdbc_packages() -> list[tuple[Path, dict[str, object]]]:
    return [
        (path, yaml.safe_load(path.read_text(encoding="utf-8")))
        for path in sorted(
            _SCENARIO_PACKAGES.glob("java/*/jdbc/*/conformance.yaml")
        )
    ]


def test_sql_contract_metadata_matches_its_resource_and_runner() -> None:
    for path, document in _contracts():
        assert set(document) == {"backend", "description", "scenarios"}
        backend = document["backend"]
        assert backend == path.stem
        assert backend in _BACKEND_REGISTRY
        registration = _BACKEND_REGISTRY[backend]
        assert callable(registration.factory)
        assert registration.system
        assert registration.client_span_type.endswith(".client")
        assert isinstance(document["description"], str)
        assert document["description"]


def test_sql_scenarios_combine_actions_and_expectations() -> None:
    for _, document in _contracts():
        scenarios = document["scenarios"]
        assert isinstance(scenarios, list)
        assert scenarios
        for scenario in scenarios:
            assert isinstance(scenario, dict)
            assert set(scenario) == {"description", "action", "expect"}
            assert isinstance(scenario["description"], str)
            assert scenario["description"]
            assert isinstance(scenario["action"], dict)
            assert isinstance(scenario["expect"], dict)


def test_every_jdbc_package_uses_its_backend_contract() -> None:
    contracts = {
        path.stem: (path, document) for path, document in _contracts()
    }
    for path, package in _jdbc_packages():
        backend = package["runner_config"]["backend"]
        contract_path, document = contracts[backend]
        scenarios = document["scenarios"]
        assert isinstance(scenarios, list)

        scenario_contract = path.parent / package["scenario_contract"]
        assert scenario_contract.resolve() == contract_path.resolve(), path
        spec = load_spec(path.parent)
        loaded_scenarios = sorted(
            spec.scenarios.values(), key=lambda scenario: scenario.index
        )
        assert [
            scenario.index for scenario in loaded_scenarios
        ] == list(range(len(scenarios))), path
        assert [
            scenario.description for scenario in loaded_scenarios
        ] == [scenario["description"] for scenario in scenarios], path
        assert [
            scenario.action for scenario in loaded_scenarios
        ] == [scenario["action"] for scenario in scenarios], path


def test_sql_server_contract_keeps_its_dialect_specific_actions() -> None:
    document = yaml.safe_load(
        (_CONTRACTS / "sql_server.yaml").read_text(encoding="utf-8")
    )
    actions = [scenario["action"] for scenario in document["scenarios"]]
    assert [action["kind"] for action in actions] == [
        "query",
        "prepared_query",
        "batch",
        "stored_procedure",
    ]
    assert actions[0]["sql"] == (
        "SELECT CASE WHEN count(*) >= 0 THEN CAST(1 AS bit) "
        "ELSE CAST(0 AS bit) END FROM conformance.items"
    )
    assert actions[3]["sql"] == "{call conformance.noop}"


def test_sql_server_batch_requires_sanitized_query_text() -> None:
    document = yaml.safe_load(
        (_CONTRACTS / "sql_server.yaml").read_text(encoding="utf-8")
    )
    attributes = document["scenarios"][2]["expect"]["spans"][0]["expect"][
        "attributes"
    ]

    assert attributes["db.query.text"] == (
        "INSERT INTO conformance.items (id, name) VALUES (?, ?)"
    )
    assert attributes["db.query.summary"] == "BATCH INSERT conformance.items"


def test_oracle_contract_keeps_its_dialect_specific_actions() -> None:
    document = yaml.safe_load(
        (_CONTRACTS / "oracle.yaml").read_text(encoding="utf-8")
    )
    actions = [scenario["action"] for scenario in document["scenarios"]]
    assert [action["kind"] for action in actions] == [
        "query",
        "prepared_query",
        "batch",
        "stored_procedure",
    ]
    assert actions[0]["sql"] == (
        "SELECT CASE WHEN count(*) >= 0 THEN 1 ELSE 0 END FROM conformance.items"
    )
    assert actions[3]["sql"] == "CALL conformance.noop()"


def test_oracle_stored_procedure_requires_native_query_telemetry() -> None:
    document = yaml.safe_load(
        (_CONTRACTS / "oracle.yaml").read_text(encoding="utf-8")
    )
    attributes = document["scenarios"][3]["expect"]["spans"][0]["expect"][
        "attributes"
    ]

    assert attributes["db.query.text"] == "CALL conformance.noop()"
    assert attributes["db.query.summary"] == "CALL conformance.noop"
    assert attributes["db.stored_procedure.name"] == "conformance.noop"


def test_oracle_contract_does_not_require_a_namespace_lookup() -> None:
    document = yaml.safe_load(
        (_CONTRACTS / "oracle.yaml").read_text(encoding="utf-8")
    )
    for scenario in document["scenarios"]:
        attributes = scenario["expect"]["spans"][0]["expect"]["attributes"]
        assert "db.namespace" not in attributes


def test_oracle_provider_keeps_actions_and_semantic_checks() -> None:
    jdbc = _SCENARIO_PACKAGES / "java" / "oracle" / "jdbc"
    provider = load_spec(jdbc / "oracle-observability")
    agent = load_spec(jdbc / "opentelemetry-javaagent")
    assert [s.action for s in provider.scenarios.values()] == [
        s.action for s in agent.scenarios.values()
    ]
    for index, scenario in enumerate(provider.scenarios.values()):
        assert scenario.metrics is None
        assert scenario.events == ()
        assert scenario.spans is not None
        namespace, query = scenario.spans
        assert namespace.count is None
        assert namespace.semantic_conventions["db.namespace"].optional
        assert namespace.semantic_conventions["db.namespace"].equals == "FREE"
        assert query.count == (2 if index == 2 else 1)
        assert "db.query.summary" in query.semantic_conventions
        text = query.semantic_conventions["db.query.text"]
        if index < 3:
            assert text.present is True
        else:
            assert text.equals == "CALL conformance.noop()"
            assert "db.stored_procedure.name" in query.semantic_conventions
        if index == 2:
            assert "db.operation.batch.size" not in query.semantic_conventions
            assert (
                query.semantic_conventions["db.query.summary"].equals
                == "INSERT conformance.items"
            )
