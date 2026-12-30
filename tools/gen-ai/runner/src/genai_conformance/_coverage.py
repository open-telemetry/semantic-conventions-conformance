# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""How to recognise a GenAI, MCP or A2A span type.

A run is reduced by asking, per registry span type, which of that type's
attributes were present. The registry declares a type's attributes but not how
to spot one — every GenAI span type carries the whole ``gen_ai.operation.name``
enum — so that knowledge lives here, and it is the only thing this domain has
to supply beyond its pin and its policies.

The advice policies match spans the same way: :func:`span_types` resolves it
against a coverage model, and the result is staged for rego as
``span-types.json``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping


@dataclass(frozen=True)
class _SpanType:
    # Every name registries have used for the type. A registry declares one.
    names: tuple[str, ...]
    # The `gen_ai.operation.name` values recorded on it.
    operations: frozenset[str] = frozenset()
    # What identifies a span that omits the operation name.
    identifying: frozenset[str] = frozenset()
    # Span name templates for registries that describe the name in a note only.
    name_templates: tuple[str, ...] = ()


INFERENCE_OPERATIONS = frozenset(
    {"chat", "generate_content", "text_completion", "complete_text"}
)

_MEMORY_OPERATIONS = frozenset(
    {
        "create_memory",
        "create_memory_store",
        "delete_memory",
        "delete_memory_store",
        "search_memory",
        "update_memory",
        "upsert_memory",
    }
)

# create_agent and plan share gen_ai.agent.{id,name} with invoke_agent, so
# nothing identifies them but the operation name.
_AGENT_ATTRIBUTES = frozenset({"gen_ai.agent.id", "gen_ai.agent.name"})
_RETRIEVAL_ATTRIBUTES = frozenset(
    {
        "gen_ai.retrieval.documents",
        "gen_ai.retrieval.query.text",
        "gen_ai.retrieval.top_k",
    }
)

_RETRIEVAL_OPERATIONS = frozenset({"retrieval", "retrieve"})

_RETRIEVAL_CLIENT = _SpanType(
    ("gen_ai.retrieval.client", "gen_ai.client.retrieval"),
    _RETRIEVAL_OPERATIONS,
    _RETRIEVAL_ATTRIBUTES,
    (
        "{gen_ai.operation.name} {gen_ai.data_source.id}",
        "{gen_ai.operation.name}",
    ),
)

_INTERNAL_AGENT = _SpanType(
    ("gen_ai.invoke_agent.internal", "gen_ai.agent.invocation"),
    frozenset({"invoke_agent", "invoke_runner", "invoke_workflow"}),
    _AGENT_ATTRIBUTES | {"gen_ai.workflow.name"},
)

# Span types and operation names are renamed in semantic-conventions-genai#648,
# #877 and #878; old and new names are both listed. When a registry declares more
# than one type for the same operation and span kind, the first one listed
# wins.
_SPAN_TYPES = (
    _SpanType(
        ("gen_ai.inference.client", "gen_ai.client.inference"),
        INFERENCE_OPERATIONS,
    ),
    _SpanType(
        (
            "gen_ai.embeddings.client",
            "gen_ai.client.embeddings",
            "gen_ai.client.embedding",
        ),
        frozenset({"embeddings", "embed"}),
        frozenset(
            {"gen_ai.embeddings.dimension.count", "gen_ai.request.encoding_formats"}
        ),
    ),
    _SpanType(
        ("gen_ai.realtime_inference.client", "gen_ai.client.realtime_inference"),
        frozenset({"realtime_inference", "generate_realtime"}),
    ),
    _SpanType(
        ("gen_ai.user_speech.internal", "gen_ai.user_speech"),
        frozenset({"user_speech", "capture_speech"}),
    ),
    _SpanType(
        ("gen_ai.execute_tool.internal", "gen_ai.execute_tool", "gen_ai.tool.call"),
        frozenset({"execute_tool", "call_tool"}),
        frozenset({"gen_ai.tool.call.id", "gen_ai.tool.name"}),
    ),
    _SpanType(
        (
            "gen_ai.fetch_response.client",
            "gen_ai.client.fetch_response",
            "gen_ai.client.response.fetch",
        ),
        frozenset({"fetch_response"}),
    ),
    _SpanType(
        ("gen_ai.create_agent.client", "gen_ai.client.agent.management"),
        frozenset({"create_agent"}),
    ),
    _SpanType(
        ("gen_ai.plan.internal", "gen_ai.agent.planning"), frozenset({"plan"})
    ),
    _SpanType(
        (
            "gen_ai.invoke_agent.client",
            "gen_ai.client.invoke_agent",
            "gen_ai.client.agent.invocation",
        ),
        frozenset({"invoke_agent"}),
        _AGENT_ATTRIBUTES,
    ),
    # Older registries have a workflow type of their own; newer ones fold
    # workflows into the in-process agent invocation below.
    _SpanType(
        ("gen_ai.invoke_workflow.internal",),
        frozenset({"invoke_workflow"}),
        frozenset({"gen_ai.workflow.name"}),
    ),
    _INTERNAL_AGENT,
    _SpanType(("gen_ai.memory.client", "gen_ai.client.memory"), _MEMORY_OPERATIONS),
    _RETRIEVAL_CLIENT,
    _SpanType(("gen_ai.retrieval",), _RETRIEVAL_OPERATIONS, _RETRIEVAL_ATTRIBUTES),
)

_KNOWN_OPERATIONS = frozenset(op for t in _SPAN_TYPES for op in t.operations)

# The protocol span types, by the method attribute that identifies them.
_PROTOCOL_SPAN_TYPES = {
    "mcp.method.name": (
        _SpanType(("mcp.client", "mcp.client.operation")),
        _SpanType(("mcp.server", "mcp.server.operation")),
    ),
    "a2a.method.name": (
        _SpanType(("a2a.client", "a2a.client.operation")),
        _SpanType(("a2a.server", "a2a.server.operation")),
    ),
}

# Refinements that carry no attribute value to select them by apply when one
# of their own attributes is on the span. Keyed by the refinement id after its
# base type, so they follow a renamed base. Listed in the order they are tried:
# a command can name a skill resource, so it goes before reading one.
_REFINEMENT_ATTRIBUTES = {
    "command": (
        "process.executable.name",
        "process.executable.path",
        "process.exit.code",
    ),
    "transfer": (
        "gen_ai.transfer.mode",
        "gen_ai.transfer.target.name",
    ),
    "read_skill_resource": ("gen_ai.skill.resource.name",),
    "load_skill": ("gen_ai.skill.name",),
}

# Refinements whose attributes other refinements share: a command or a
# resource read can name a skill too, so a span selected by them may still
# follow another definition.
_AMBIGUOUS_REFINEMENTS = frozenset({"load_skill"})

# Provider refinement id prefixes that are not a `gen_ai.provider.name` value.
_REFINEMENT_PROVIDERS = {"azure.ai": "azure.ai.inference"}

# Recommended attributes that are not always available, so not expected.
_EXCLUDED_RECOMMENDED = frozenset(
    {
        "gen_ai.request.temperature",
        "gen_ai.request.max_tokens",
        "gen_ai.request.top_p",
        "gen_ai.request.stop_sequences",
        "gen_ai.request.presence_penalty",
        "gen_ai.request.frequency_penalty",
        "gen_ai.usage.cache_creation.input_tokens",
        "gen_ai.usage.cache_read.input_tokens",
        "gen_ai.tool.description",
        # From provider refinements: present only when the response or the
        # request has them.
        "gen_ai.request.top_k",
        "openai.response.system_fingerprint",
        "aws.bedrock.knowledge_base.id",
    }
)

# The in-process agent span recommends these only "when
# `gen_ai.operation.name` is `invoke_agent`", not for `invoke_workflow` or
# `invoke_{framework_entrypoint}`. The model keeps only the level, so the
# condition is restated here. Others, like `gen_ai.request.model`, carry
# extra conditions ("if applicable") that can't be checked.
_INVOKE_AGENT_CONDITIONALLY_EXPECTED = frozenset(
    {
        "gen_ai.response.finish_reasons",
        "gen_ai.usage.input_tokens",
        "gen_ai.usage.output_tokens",
    }
)

_TEMPLATE_PART = re.compile(r"\{([^}]+)\}|([^{]+)")


def _parse_template(pattern: str) -> dict[str, Any]:
    """A ``{attr} literal`` pattern in the registry's resolved template shape."""
    parts = [
        {"type": "attribute", "attribute": attribute}
        if attribute
        else {"type": "literal", "value": literal}
        for attribute, literal in _TEMPLATE_PART.findall(pattern)
    ]
    return {
        "pattern": pattern,
        "attributes": [p["attribute"] for p in parts if p["type"] == "attribute"],
        "parts": parts,
    }


def _declared(span_type: _SpanType, spans: Mapping[str, Any]) -> str | None:
    return next((name for name in span_type.names if name in spans), None)


def _own_id(refinement: str, base_names: tuple[str, ...]) -> str:
    """The refinement id after its base, whichever name the base had."""
    for name in sorted(base_names, key=len, reverse=True):
        if refinement.startswith(f"{name}."):
            return refinement.removeprefix(f"{name}.")
    return refinement


def _refinement_match(
    refinement: str, base: str, base_names: tuple[str, ...]
) -> dict[str, Any] | None:
    """How to tell that a span follows ``refinement`` rather than ``base``.

    Provider refinements are named ``{provider}.{base}``, with or without the
    base's ``gen_ai.`` prefix, and apply when ``gen_ai.provider.name`` is that
    provider.
    """
    own = _own_id(refinement, base_names)
    if attributes := _REFINEMENT_ATTRIBUTES.get(own):
        match: dict[str, Any] = {"any_present": list(attributes)}
        if own in _AMBIGUOUS_REFINEMENTS:
            match["ambiguous"] = True
        return match
    for suffix in (base, base.removeprefix("gen_ai.")):
        if refinement.endswith(f".{suffix}"):
            prefix = refinement.removesuffix(f".{suffix}")
            return {"provider": _REFINEMENT_PROVIDERS.get(prefix, prefix)}
    return None


def _expected(
    definition: Mapping[str, Any], operation: str, internal_agent: bool
) -> list[str]:
    expected: set[str] = set()
    for attribute, level in definition.get("attributes", {}).items():
        if level == "required" or (
            level == "recommended" and attribute not in _EXCLUDED_RECOMMENDED
        ):
            expected.add(attribute)
        elif (
            internal_agent
            and operation == "invoke_agent"
            and level == "recommended_conditional"
            and attribute in _INVOKE_AGENT_CONDITIONALLY_EXPECTED
        ):
            expected.add(attribute)
    return sorted(expected)


@dataclass
class SpanTypes:
    """The span types a registry declares, keyed the way spans are matched."""

    # operation -> span kind -> span type
    operations: dict[str, dict[str, str]] = field(
        default_factory=dict[str, dict[str, str]]
    )
    # method attribute -> span kind -> span type
    protocols: dict[str, dict[str, str]] = field(
        default_factory=dict[str, dict[str, str]]
    )
    # span type -> attributes that identify it without an operation name
    identifying: dict[str, frozenset[str]] = field(
        default_factory=dict[str, frozenset[str]]
    )
    kinds: dict[str, str] = field(default_factory=dict[str, str])
    retrieval_client: str | None = None
    # what the policies read, as ``data["span-types"]``
    policy: dict[str, Any] = field(default_factory=dict[str, Any])


def span_types(coverage_model: Mapping[str, Any]) -> SpanTypes:
    """Resolve the known span types against what the registry declares."""
    spans = coverage_model["spans"]
    resolved = SpanTypes()
    policy: dict[str, dict[str, list[dict[str, Any]]]] = {}
    claimed: dict[str, set[str]] = {}

    for span_type in _SPAN_TYPES:
        name = _declared(span_type, spans)
        if name is None:
            continue
        definition = spans[name]
        kind = definition.get("kind")
        resolved.kinds[name] = kind
        # Like operations, an identifying attribute goes to the first type of
        # a kind that lists it, e.g. a declared workflow type keeps
        # `gen_ai.workflow.name` from the in-process agent type.
        kind_claimed = claimed.setdefault(kind, set())
        if identifying := span_type.identifying - kind_claimed:
            resolved.identifying[name] = identifying
            kind_claimed.update(identifying)
        for operation in sorted(span_type.operations):
            if kind in resolved.operations.setdefault(operation, {}):
                continue
            resolved.operations[operation][kind] = name
            policy.setdefault(operation, {})[kind] = _candidates(
                name, span_type, spans, operation
            )

    for method, protocol_types in _PROTOCOL_SPAN_TYPES.items():
        for span_type in protocol_types:
            name = _declared(span_type, spans)
            if name is not None:
                kind = spans[name].get("kind")
                resolved.protocols.setdefault(method, {}).setdefault(kind, name)

    resolved.retrieval_client = _declared(_RETRIEVAL_CLIENT, spans)
    resolved.policy = {"operations": policy, "protocols": resolved.protocols}
    return resolved


def _candidates(
    base: str, span_type: _SpanType, spans: Mapping[str, Any], operation: str
) -> list[dict[str, Any]]:
    """The definitions a span of ``base`` may follow, most specific first."""
    internal_agent = base in _INTERNAL_AGENT.names
    fallback = [_parse_template(p) for p in span_type.name_templates]

    def candidate(name: str, match: dict[str, Any] | None) -> dict[str, Any]:
        definition = spans[name]
        entry: dict[str, Any] = {
            "type": name,
            "name": definition.get("name") or fallback,
            "expected": _expected(definition, operation, internal_agent),
        }
        if match:
            entry["match"] = match
        return entry

    order = list(_REFINEMENT_ATTRIBUTES)

    def tried(refinement: str) -> tuple[int, str]:
        own = _own_id(refinement, span_type.names)
        return (order.index(own) if own in order else 0, refinement)

    refinements = sorted(spans[base].get("refinements", {}), key=tried)
    return [
        candidate(refinement, match)
        for refinement in refinements
        if refinement in spans
        and (match := _refinement_match(refinement, base, span_type.names)) is not None
    ] + [candidate(base, None)]


def _a2a_transport_span_type(
    attributes: Mapping[str, object], present: set[str]
) -> str | None:
    """The A2A refinement of a transport's server span, if it is one.

    An A2A request handled within an instrumented HTTP or gRPC server call
    enriches that call's span instead of nesting an ``a2a.server`` span, and
    the registry refines ``http.server`` and ``rpc.grpc.call.server`` for it.
    """
    rpc_system = attributes.get(
        "rpc.system.name", attributes.get("rpc.system")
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
    spans = coverage_model["spans"]
    resolved = span_types(coverage_model)

    def classify_span(
        span_name: str, span_kind: str, attributes: Mapping[str, object]
    ) -> set[str]:
        """The span types a span belongs to.

        ``mcp.method.name`` or ``a2a.method.name`` identifies an MCP or A2A
        span before GenAI attributes are considered: MCP spans can carry GenAI
        compatibility attributes, and A2A spans carry the agent's
        ``gen_ai.agent.*`` attributes. An A2A server span that is also the
        transport's HTTP or gRPC server span is that transport's A2A
        refinement. Otherwise, ``gen_ai.operation.name`` names the type. If the
        operation is absent, attributes specific to the type identify it. When
        the operation is present, it takes precedence: an inference span holding
        ``gen_ai.agent.id`` is not an agent invocation.

        ``span_name`` is unused; it is accepted to match the runner's
        signature.
        """
        del span_name
        present = {
            name for name, value in attributes.items() if value is not None
        }
        kind = span_kind.lower()

        if "a2a.method.name" in present and kind == "server":
            transport_span_type = _a2a_transport_span_type(attributes, present)
            if transport_span_type is not None and transport_span_type in spans:
                return {transport_span_type}

        for method, by_kind in resolved.protocols.items():
            if method in present and kind in by_kind:
                return {by_kind[kind]}

        operation = str(attributes.get("gen_ai.operation.name", "")).lower()
        if operation in _KNOWN_OPERATIONS:
            # A span of the wrong kind still counts toward its operation's
            # types. A known operation the registry has no type for is not
            # guessed from attributes.
            by_kind = resolved.operations.get(operation, {})
            if kind in by_kind:
                return {by_kind[kind]}
            return set(by_kind.values())

        matched = {
            name
            for name, identifying in resolved.identifying.items()
            if identifying & present
        }
        # Agent spans can also carry a data source ID. Use it only as a
        # last-resort hint for the client retrieval span type.
        if (
            not matched
            and kind == "client"
            and "gen_ai.data_source.id" in present
            and resolved.retrieval_client
        ):
            matched.add(resolved.retrieval_client)

        # Span kind separates otherwise identical types, e.g. an agent invoked
        # over the wire (client) from one running in-process (internal).
        of_this_kind = {t for t in matched if resolved.kinds.get(t) == kind}
        return of_this_kind or matched

    return classify_span
