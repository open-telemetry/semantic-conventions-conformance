# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""How to recognise database client span types."""

from __future__ import annotations

from typing import Any, Callable, Mapping

from ._registry import BACKENDS

_SYSTEM_SPAN_TYPES = {
    registration.system: registration.client_span_type
    for registration in BACKENDS.values()
}


def classify_span(
    span_name: str, span_kind: str, attributes: Mapping[str, object]
) -> set[str]:
    """Return the database span types described by a client span."""
    del span_name
    kind = span_kind.upper().removeprefix("SPAN_KIND_")
    if kind != "CLIENT":
        return set()

    system = attributes.get("db.system.name", attributes.get("db.system"))
    if not isinstance(system, str):
        return set()

    if span_type := _SYSTEM_SPAN_TYPES.get(system):
        return {span_type}
    return set()


def classifier(
    coverage_model: Mapping[str, Any],
) -> Callable[[str, str, Mapping[str, object]], set[str]]:
    """Build a classifier restricted to span types in the resolved registry."""
    spans = coverage_model["spans"]
    client_span_types = {
        registration.client_span_type
        for registration in BACKENDS.values()
        if isinstance(spans.get(registration.client_span_type), Mapping)
        and spans[registration.client_span_type].get("kind") == "client"
    }

    def classify(
        span_name: str, span_kind: str, attributes: Mapping[str, object]
    ) -> set[str]:
        return classify_span(span_name, span_kind, attributes) & client_span_types

    return classify
