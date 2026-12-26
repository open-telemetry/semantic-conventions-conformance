# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
import yaml

from otel_sql_test_client import (
    SCENARIO_ACTION_VARIABLE,
    Batch,
    PreparedQuery,
    Query,
    StoredProcedure,
    parse_action,
    selected_scenario,
)

CONTRACTS = sorted(
    (Path(__file__).resolve().parents[2] / "contracts").glob("*.yaml")
)


def prepared(sql: str, *values: object) -> str:
    return json.dumps(
        {
            "kind": "prepared_query",
            "sql": sql,
            "parameters": [
                {"type": "integer", "value": value} for value in values
            ],
        }
    )


@pytest.mark.parametrize(
    ("action", "operation"),
    [
        ({"kind": "query", "sql": "SELECT 1"}, Query("SELECT 1")),
        (
            {"kind": "batch", "statements": ["SELECT 1", "SELECT 2"]},
            Batch(("SELECT 1", "SELECT 2")),
        ),
        (
            {"kind": "stored_procedure", "sql": "CALL noop()"},
            StoredProcedure("CALL noop()"),
        ),
    ],
)
def test_parses_the_selected_action(
    monkeypatch: pytest.MonkeyPatch, action: dict[str, Any], operation: object
) -> None:
    monkeypatch.setenv(SCENARIO_ACTION_VARIABLE, json.dumps(action))
    assert selected_scenario() == operation


def test_requires_a_selected_action(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(SCENARIO_ACTION_VARIABLE, raising=False)
    with pytest.raises(ValueError, match="is not set"):
        selected_scenario()


def test_renders_numbered_placeholders() -> None:
    operation = parse_action(prepared("SELECT ${1}, '?', ${2}", -1, 2))
    assert operation == PreparedQuery("SELECT ${1}, '?', ${2}", (-1, 2))
    assert operation.render_sql("${}".format) == "SELECT $1, '?', $2"
    assert operation.render_sql(lambda _: "%s") == "SELECT %s, '?', %s"


@pytest.mark.parametrize("contract", CONTRACTS, ids=lambda path: path.stem)
def test_parses_every_shared_action(contract: Path) -> None:
    scenarios = yaml.safe_load(contract.read_text(encoding="utf-8"))[
        "scenarios"
    ]
    assert scenarios
    for scenario in scenarios:
        parse_action(json.dumps(scenario["action"]))


@pytest.mark.parametrize(
    ("action", "message"),
    [
        ("{", "invalid JSON"),
        ('{"kind":"query","sql":"SELECT 1"} {}', "invalid JSON"),
        ('{"kind":"query","sql":"A","sql":"B"}', "duplicate field"),
        ("[]", "JSON object"),
        ('{"kind":"other"}', "unknown SQL operation kind"),
        ('{"sql":"SELECT 1"}', "unknown SQL operation kind"),
        ('{"kind":"query"}', "query SQL must be"),
        ('{"kind":"query","sql":" "}', "query SQL must be"),
        ('{"kind":"query","sql":1}', "query SQL must be"),
        ('{"kind":"query","sql":"A","statements":[]}', "unknown field"),
        ('{"kind":"batch","statements":"SELECT 1"}', "non-empty JSON array"),
        ('{"kind":"batch","statements":[]}', "non-empty JSON array"),
        ('{"kind":"batch","statements":["A",""]}', r"statement\[1\]"),
        ('{"kind":"stored_procedure"}', "stored procedure SQL must be"),
        (prepared("SELECT 1"), "non-empty JSON array"),
        (
            '{"kind":"prepared_query","sql":"${1}",'
            '"parameters":[{"type":"string","value":"1"}]}',
            "unsupported parameter type",
        ),
        (
            '{"kind":"prepared_query","sql":"${1}",'
            '"parameters":[{"name":"id","type":"integer","value":1}]}',
            "unknown field",
        ),
        (prepared("SELECT ${1}", 1.0), "32-bit integer"),
        (prepared("SELECT ${1}", True), "32-bit integer"),
        (prepared("SELECT ${1}", 2**31), "32-bit integer"),
        (prepared("SELECT 1", 1), "placeholders"),
        (prepared("SELECT ${1}, ${1}", 1), "placeholders"),
        (prepared("SELECT ${2}, ${1}", 1, 2), "placeholders"),
        (prepared("SELECT ${1}, ${2}", 1), "placeholders"),
        (prepared("SELECT ${id}", 1), "placeholders"),
        (prepared("SELECT ${1", 1), "placeholders"),
    ],
)
def test_rejects_invalid_actions(action: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        parse_action(action)
