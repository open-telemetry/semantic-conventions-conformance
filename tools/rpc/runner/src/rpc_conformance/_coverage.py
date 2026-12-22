# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""How to recognise an RPC span type."""

from __future__ import annotations

from typing import Any, Callable, Mapping

# semconv v1.46.0 renamed rpc.call.{client,server} to rpc.{client,server}.call.
_SPAN_TYPES = {
    "CLIENT": {"rpc.client.call", "rpc.call.client"},
    "SERVER": {"rpc.server.call", "rpc.call.server"},
}


def classify_span(
    span_name: str, span_kind: str, attributes: Mapping[str, object]
) -> set[str]:
    """Return the RPC span types (old and new ids) for a client or server call."""
    del span_name
    if attributes.get("rpc.system.name") is None:
        return set()
    kind = span_kind.upper().removeprefix("SPAN_KIND_")
    return set(_SPAN_TYPES.get(kind, ()))


def classifier(
    coverage_model: Mapping[str, Any],
) -> Callable[[str, str, Mapping[str, object]], set[str]]:
    """Build a classifier restricted to span types in the resolved registry."""
    declared = (_SPAN_TYPES["CLIENT"] | _SPAN_TYPES["SERVER"]) & set(
        coverage_model["spans"]
    )

    def classify(
        span_name: str, span_kind: str, attributes: Mapping[str, object]
    ) -> set[str]:
        return classify_span(span_name, span_kind, attributes) & declared

    return classify
