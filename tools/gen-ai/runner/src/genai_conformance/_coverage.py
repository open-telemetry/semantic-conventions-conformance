# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""How to recognise a GenAI, MCP or A2A span type.

A run is reduced by asking, per registry span type, which of that type's
attributes were present. The registry declares a type's attributes but not how
to spot one — every GenAI span type carries the whole ``gen_ai.operation.name``
enum — so that knowledge lives here, and it is the only thing this domain has
to supply beyond its pin and its policies.
"""

from __future__ import annotations

from typing import Any, Callable, Mapping

# The protocol span types, by the method attribute that identifies them and
# then by span kind.
_PROTOCOL_SPAN_TYPES = {
    "mcp.method.name": {"client": "mcp.client", "server": "mcp.server"},
    "a2a.method.name": {"client": "a2a.client", "server": "a2a.server"},
}

# Which operation names belong to which span type.
_OPERATION_NAMES = {
    "gen_ai.create_agent.client": {"create_agent"},
    "gen_ai.embeddings.client": {"embeddings"},
    "gen_ai.execute_tool.internal": {"execute_tool"},
    "gen_ai.execute_tool": {"execute_tool"},
    "gen_ai.fetch_response.client": {"fetch_response"},
    "gen_ai.inference.client": {"chat", "generate_content", "text_completion"},
    "gen_ai.invoke_agent.client": {"invoke_agent"},
    "gen_ai.invoke_agent.internal": {"invoke_agent", "invoke_runner"},
    "gen_ai.invoke_workflow.internal": {"invoke_workflow"},
    "gen_ai.memory.client": {
        "create_memory",
        "create_memory_store",
        "delete_memory",
        "delete_memory_store",
        "search_memory",
        "update_memory",
        "upsert_memory",
    },
    "gen_ai.plan.internal": {"plan"},
    "gen_ai.retrieval.client": {"retrieval"},
    "gen_ai.retrieval": {"retrieval"},
    # Newer registries name span types gen_ai.{kind}.{operation}. A registry
    # declares one name per type, and the classifier keeps whichever it declares.
    "gen_ai.client.embeddings": {"embeddings"},
    "gen_ai.client.inference": {"chat", "generate_content", "text_completion"},
    "gen_ai.client.invoke_agent": {"invoke_agent"},
}

# What identifies a span that omits the operation name. create_agent and plan
# share gen_ai.agent.{id,name} with invoke_agent, so nothing identifies them
# but the operation name.
_EMBEDDINGS_ATTRIBUTES = {
    "gen_ai.embeddings.dimension.count",
    "gen_ai.request.encoding_formats",
}
_AGENT_ATTRIBUTES = {"gen_ai.agent.id", "gen_ai.agent.name"}
_TOOL_ATTRIBUTES = {"gen_ai.tool.call.id", "gen_ai.tool.name"}
_RETRIEVAL_ATTRIBUTES = {
    "gen_ai.retrieval.documents",
    "gen_ai.retrieval.query.text",
    "gen_ai.retrieval.top_k",
}
_IDENTIFYING_ATTRIBUTES = {
    "gen_ai.client.embeddings": _EMBEDDINGS_ATTRIBUTES,
    "gen_ai.embeddings.client": _EMBEDDINGS_ATTRIBUTES,
    "gen_ai.execute_tool.internal": _TOOL_ATTRIBUTES,
    "gen_ai.execute_tool": _TOOL_ATTRIBUTES,
    "gen_ai.client.invoke_agent": _AGENT_ATTRIBUTES,
    "gen_ai.invoke_agent.client": _AGENT_ATTRIBUTES,
    "gen_ai.invoke_agent.internal": {"gen_ai.agent.id", "gen_ai.agent.name"},
    "gen_ai.invoke_workflow.internal": {"gen_ai.workflow.name"},
    "gen_ai.retrieval.client": _RETRIEVAL_ATTRIBUTES,
    "gen_ai.retrieval": _RETRIEVAL_ATTRIBUTES,
}

# Types newer registries fold into another one, e.g. workflows became
# in-process agent invocations.
_FOLDED_INTO = {
    "gen_ai.invoke_workflow.internal": "gen_ai.invoke_agent.internal",
}


def _a2a_transport_span_type(
    attributes: Mapping[str, object], present: set[str]
) -> str | None:
    """The A2A refinement of a transport's server span, if it is one.

    An A2A request handled within an instrumented HTTP or gRPC server call
    enriches that call's span instead of nesting an ``a2a.server`` span, and
    the registry refines ``http.server`` and ``rpc.grpc.call.server`` for it.
    """
    rpc_system = attributes.get("rpc.system.name") or attributes.get(
        "rpc.system"
    )
    if rpc_system == "grpc":
        return "a2a.grpc.server"
    if {"http.request.method", "http.method"} & present:
        return "a2a.http.server"
    return None


def classifier(
    coverage_model: Mapping[str, Any],
) -> Callable[[str, str, Mapping[str, object]], set[str]]:
    """Build the classifier, reading span kinds out of the coverage model."""

    def classify_span(
        span_name: str, span_kind: str, attributes: Mapping[str, object]
    ) -> set[str]:
        """The span types a span belongs to.

        ``mcp.method.name`` or ``a2a.method.name`` identifies an MCP or A2A
        span before GenAI attributes are considered: MCP spans can carry GenAI
        compatibility attributes, and A2A spans carry the agent's
        ``gen_ai.agent.*`` attributes. An A2A server span that is also the
        transport's HTTP or gRPC server span is that transport's A2A
        refinement. Otherwise, ``gen_ai.operation.name`` names the type. If the operation is absent, attributes specific to the type
        identify it. When the operation is present, it takes precedence: an
        inference span holding ``gen_ai.agent.id`` is not an agent invocation.

        ``span_name`` is unused; it is accepted to match the runner's
        signature.
        """
        del span_name
        present = {
            name for name, value in attributes.items() if value is not None
        }
        spans = coverage_model["spans"]
        kind = span_kind.lower()

        if "a2a.method.name" in present and kind == "server":
            transport_span_type = _a2a_transport_span_type(attributes, present)
            if transport_span_type is not None and transport_span_type in spans:
                return {transport_span_type}

        for method, span_types in _PROTOCOL_SPAN_TYPES.items():
            protocol_span_type = span_types.get(kind)
            if (
                method in present
                and protocol_span_type is not None
                and protocol_span_type in spans
            ):
                return {protocol_span_type}

        operation = str(attributes.get("gen_ai.operation.name", "")).lower()

        named = {
            span_type
            for span_type, operations in _OPERATION_NAMES.items()
            if operation in operations
        }
        matched = named or {
            span_type
            for span_type, identifying in _IDENTIFYING_ATTRIBUTES.items()
            if identifying & present
        }
        # Agent spans can also carry a data source ID. Use it only as a
        # last-resort hint for the deprecated client retrieval span type.
        if not matched and kind == "client" and "gen_ai.data_source.id" in present:
            matched.add("gen_ai.retrieval.client")

        matched = {
            t if t in spans else _FOLDED_INTO.get(t, t) for t in matched
        }
        matched = {t for t in matched if t in spans} or matched

        # Span kind separates otherwise identical types, e.g. an agent invoked
        # over the wire (client) from one running in-process (internal).
        of_this_kind = {
            span_type
            for span_type in matched
            if spans.get(span_type, {}).get("kind") == kind
        }
        return of_this_kind or matched

    return classify_span
