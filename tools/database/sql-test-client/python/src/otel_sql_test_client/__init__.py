# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""The SQL operation the conformance runner selected, as a typed value.

The runner reads a backend's contract, selects one scenario, and injects only
its ``action`` as JSON. A client workload translates the operation returned by
:func:`selected_scenario` into its own library's calls.

Parsing is strict, like the Java helper's: unknown or duplicate fields, wrong
types, and misnumbered placeholders raise :class:`ValueError`.
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Union, cast

__all__ = [
    "SCENARIO_ACTION_VARIABLE",
    "Batch",
    "Operation",
    "PreparedQuery",
    "Query",
    "StoredProcedure",
    "parse_action",
    "selected_scenario",
]

SCENARIO_ACTION_VARIABLE = "OTEL_CONFORMANCE_SCENARIO_ACTION"

# Also matches malformed and unterminated placeholders, so validation sees them.
_PLACEHOLDER = re.compile(r"\$\{[^}]*(?:\}|\Z)")


@dataclass(frozen=True)
class Query:
    """A direct query."""

    sql: str


@dataclass(frozen=True)
class PreparedQuery:
    """A query with ``${1}``, ``${2}`` placeholders and their ordered values."""

    sql: str
    parameters: tuple[int, ...]

    def render_sql(self, bind_marker: Callable[[int], str]) -> str:
        """Replace each placeholder with the client's marker for its index.

        Indexes start at one.
        """
        return _PLACEHOLDER.sub(
            lambda match: bind_marker(int(match.group()[2:-1])), self.sql
        )


@dataclass(frozen=True)
class Batch:
    """Statements executed as one batch."""

    statements: tuple[str, ...]


@dataclass(frozen=True)
class StoredProcedure:
    """A stored procedure call, as backend-specific SQL."""

    sql: str


Operation = Union[Query, PreparedQuery, Batch, StoredProcedure]


def selected_scenario() -> Operation:
    """The operation the conformance runner selected for this process."""
    action = os.environ.get(SCENARIO_ACTION_VARIABLE)
    if action is None:
        raise ValueError(f"{SCENARIO_ACTION_VARIABLE} is not set")
    return parse_action(action)


def parse_action(raw_action: str) -> Operation:
    """Parse one scenario's ``action`` JSON."""
    try:
        document: object = json.loads(
            raw_action, object_pairs_hook=_without_duplicates
        )
    except ValueError as error:
        raise ValueError(
            f"{SCENARIO_ACTION_VARIABLE} contains invalid JSON: {error}"
        ) from error
    action = _object(document, SCENARIO_ACTION_VARIABLE)
    kind = action.get("kind")
    if kind == "query":
        _only_fields(action, "query", "kind", "sql")
        return Query(_text(action.get("sql"), "query SQL"))
    if kind == "prepared_query":
        return _prepared_query(action)
    if kind == "batch":
        _only_fields(action, "batch", "kind", "statements")
        return Batch(
            tuple(
                _text(statement, f"batch statement[{index}]")
                for index, statement in enumerate(
                    _list(action.get("statements"), "batch statements")
                )
            )
        )
    if kind == "stored_procedure":
        _only_fields(action, "stored procedure", "kind", "sql")
        return StoredProcedure(
            _text(action.get("sql"), "stored procedure SQL")
        )
    raise ValueError(f"unknown SQL operation kind: {kind!r}")


def _prepared_query(action: Mapping[str, object]) -> PreparedQuery:
    _only_fields(action, "prepared query", "kind", "sql", "parameters")
    sql = _text(action.get("sql"), "prepared query SQL")
    parameters = tuple(
        _integer(entry, f"prepared query parameter[{index}]")
        for index, entry in enumerate(
            _list(action.get("parameters"), "prepared query parameters")
        )
    )
    placeholders: list[str] = _PLACEHOLDER.findall(sql)
    expected = [f"${{{index}}}" for index in range(1, len(parameters) + 1)]
    if placeholders != expected:
        raise ValueError(
            "prepared query SQL placeholders must match its parameters, once "
            f"each in ascending order: expected {expected}, got {placeholders}"
        )
    return PreparedQuery(sql, parameters)


def _integer(value: object, label: str) -> int:
    entry = _object(value, label)
    _only_fields(entry, label, "type", "value")
    if entry.get("type") != "integer":
        raise ValueError(
            f"{label} has unsupported parameter type: {entry.get('type')!r}"
        )
    number = entry.get("value")
    # `bool` is an `int` in Python. The range is the Java helper's `int`.
    if (
        not isinstance(number, int)
        or isinstance(number, bool)
        or not -(2**31) <= number < 2**31
    ):
        raise ValueError(f"{label} must have a 32-bit integer value")
    return number


def _without_duplicates(pairs: list[tuple[str, object]]) -> dict[str, object]:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("duplicate field")
    return fields


def _object(value: object, label: str) -> Mapping[str, object]:
    if not isinstance(value, dict):
        raise ValueError(f"{label} must contain a JSON object")
    return cast("dict[str, object]", value)


def _list(value: object, label: str) -> list[object]:
    if not isinstance(value, list) or not value:
        raise ValueError(f"{label} must be a non-empty JSON array")
    return cast("list[object]", value)


def _text(value: object, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-blank string")
    return value


def _only_fields(
    fields: Mapping[str, object], label: str, *allowed: str
) -> None:
    unknown = sorted(set(fields) - set(allowed))
    if unknown:
        raise ValueError(f"{label} has unknown field(s): {unknown}")
