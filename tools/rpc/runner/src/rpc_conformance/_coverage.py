# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""How to recognise an RPC span type."""

from __future__ import annotations

from typing import Any, Callable, Mapping


def classify_span(
    span_name: str, span_kind: str, attributes: Mapping[str, object]
) -> set[str]:
    """Classify RPC calls by their required system name and span kind."""
    del span_name
    if attributes.get("rpc.system.name") is None:
        return set()
    kind = span_kind.upper().removeprefix("SPAN_KIND_")
    return (
        {f"rpc.call.{kind.lower()}"} if kind in ("CLIENT", "SERVER") else set()
    )


def classifier(
    coverage_model: Mapping[str, Any],
) -> Callable[[str, str, Mapping[str, object]], set[str]]:
    """Return the RPC classifier for a run."""
    del coverage_model
    return classify_span
