# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Classifying GenAI spans, and what the resolved coverage model holds.

The model is what weaver resolved out of the pinned registry: every span type,
metric and event it declares. A provider refinement keeps its own id, so what
``openai.gen_ai.client.inference`` adds is not coverage of ``gen_ai.client.inference``.
How a run is *reduced* against that model belongs to the runner; see
``tools/runner/tests/test_semconv.py``.

Needs the pinned registry and the model resolved out of it.
"""

from __future__ import annotations

import pytest

from genai_conformance import DOMAIN
from genai_conformance._coverage import span_types
from opentelemetry.conformance import check_weaver
from opentelemetry.conformance._report import Observed
from opentelemetry.conformance._semconv import _reduce


@pytest.fixture(name="model", scope="module")
def _model():
    check_weaver()
    return DOMAIN.coverage_model


@pytest.fixture(name="classify_span", scope="module")
def _classify_span(model):
    return DOMAIN.classifier(model)


@pytest.fixture(name="mcp_classify_span", scope="module")
def _mcp_classify_span():
    """Classify without requiring the externally resolved registry model."""
    return DOMAIN.classifier(
        {
            "spans": {
                "gen_ai.execute_tool.internal": {"kind": "internal"},
                "mcp.client": {"kind": "client"},
                "mcp.server": {"kind": "server"},
            }
        }
    )


@pytest.fixture(name="a2a_classify_span", scope="module")
def _a2a_classify_span():
    """Classify without requiring the externally resolved registry model."""
    return DOMAIN.classifier(
        {
            "spans": {
                "gen_ai.client.invoke_agent": {"kind": "client"},
                "gen_ai.invoke_agent.internal": {"kind": "internal"},
                "a2a.client": {"kind": "client"},
                "a2a.server": {"kind": "server"},
                "a2a.http.server": {"kind": "server"},
                "a2a.grpc.server": {"kind": "server"},
            }
        }
    )


@pytest.fixture(name="reduce_for")
def _reduce_for(model):
    """Reduce a run that emitted the given signals carrying every attribute."""

    def build(span_types=(), events=(), metrics=(), entities=()):
        def signals(names, section):
            return {
                name: set(model[section][name]["attributes"])
                for name in names
            }

        resources = {
            attr
            for name in entities
            for part in ("identity", "description")
            for attr in model.get("entities", {}).get(name, {}).get(part, {})
        }

        return _reduce(
            Observed(
                spans=signals(span_types, "spans"),
                events=signals(events, "events"),
                metrics=signals(metrics, "metrics"),
                resources=resources,
            ),
            model,
        )

    return build


def test_the_operation_name_names_the_span_type(classify_span) -> None:
    assert classify_span(
        "chat gpt-4", "client", {"gen_ai.operation.name": "chat"}
    ) == {"gen_ai.client.inference"}


@pytest.mark.parametrize(
    ("span_kind", "span_type"),
    [("client", "mcp.client"), ("server", "mcp.server")],
)
def test_mcp_method_takes_precedence_over_genai_compatibility_attributes(
    mcp_classify_span, span_kind, span_type
) -> None:
    assert mcp_classify_span(
        "tools/call get_weather",
        span_kind,
        {
            "mcp.method.name": "tools/call",
            "gen_ai.operation.name": "execute_tool",
            "gen_ai.tool.name": "get_weather",
        },
    ) == {span_type}


def test_mcp_method_does_not_reclassify_an_internal_tool_span(
    mcp_classify_span,
) -> None:
    assert mcp_classify_span(
        "execute_tool get_weather",
        "internal",
        {
            "mcp.method.name": "tools/call",
            "gen_ai.operation.name": "execute_tool",
            "gen_ai.tool.name": "get_weather",
        },
    ) == {"gen_ai.execute_tool.internal"}


def test_mcp_method_falls_back_when_registry_has_no_mcp_span_type() -> None:
    classify_span = DOMAIN.classifier(
        {
            "spans": {
                "gen_ai.execute_tool.internal": {"kind": "internal"},
            }
        }
    )

    assert classify_span(
        "tools/call get_weather",
        "client",
        {
            "mcp.method.name": "tools/call",
            "gen_ai.operation.name": "execute_tool",
        },
    ) == {"gen_ai.execute_tool.internal"}


@pytest.mark.parametrize(
    ("span_kind", "span_type"),
    [("client", "a2a.client"), ("server", "a2a.server")],
)
def test_a2a_method_takes_precedence_over_agent_attributes(
    a2a_classify_span, span_kind, span_type
) -> None:
    assert a2a_classify_span(
        "SendMessage",
        span_kind,
        {
            "a2a.method.name": "SendMessage",
            "gen_ai.agent.name": "echo-agent",
            "gen_ai.conversation.id": "context-1",
        },
    ) == {span_type}


def test_a2a_method_does_not_reclassify_an_internal_agent_span(
    a2a_classify_span,
) -> None:
    assert a2a_classify_span(
        "invoke_agent echo-agent",
        "internal",
        {"a2a.method.name": "SendMessage", "gen_ai.agent.name": "echo-agent"},
    ) == {"gen_ai.invoke_agent.internal"}


def test_a2a_method_falls_back_when_registry_has_no_a2a_span_type() -> None:
    classify_span = DOMAIN.classifier(
        {"spans": {"gen_ai.client.invoke_agent": {"kind": "client"}}}
    )

    assert classify_span(
        "SendMessage",
        "client",
        {"a2a.method.name": "SendMessage", "gen_ai.agent.name": "echo-agent"},
    ) == {"gen_ai.client.invoke_agent"}


@pytest.mark.parametrize(
    ("transport", "span_type"),
    [
        ({"http.request.method": "POST"}, "a2a.http.server"),
        ({"http.method": "POST"}, "a2a.http.server"),
        ({"rpc.system.name": "grpc"}, "a2a.grpc.server"),
        ({"rpc.system": "grpc"}, "a2a.grpc.server"),
        (
            {
                "rpc.system.name": "",
                "rpc.system": "grpc",
                "http.request.method": "POST",
            },
            "a2a.http.server",
        ),
    ],
)
def test_an_enriched_transport_server_span_is_its_a2a_refinement(
    a2a_classify_span, transport, span_type
) -> None:
    assert a2a_classify_span(
        "SendMessage",
        "server",
        {"a2a.method.name": "SendMessage", **transport},
    ) == {span_type}


@pytest.mark.parametrize(
    "transport",
    [
        {},
        {"rpc.system.name": "connect_rpc"},
    ],
)
def test_a_server_span_without_a_known_transport_stays_a2a_server(
    a2a_classify_span, transport
) -> None:
    assert a2a_classify_span(
        "SendMessage",
        "server",
        {"a2a.method.name": "SendMessage", **transport},
    ) == {"a2a.server"}


def test_an_a2a_client_span_over_http_stays_a2a_client(
    a2a_classify_span,
) -> None:
    assert a2a_classify_span(
        "SendMessage",
        "client",
        {"a2a.method.name": "SendMessage", "http.request.method": "POST"},
    ) == {"a2a.client"}


@pytest.mark.parametrize(
    ("span_kind", "attributes"),
    [
        ("server", {"http.request.method": "POST"}),
        ("internal", {"asgi.event.type": "http.response.body"}),
    ],
)
def test_a_transport_span_without_an_a2a_method_has_no_type(
    a2a_classify_span, span_kind, attributes
) -> None:
    assert a2a_classify_span("POST /", span_kind, attributes) == set()


def test_an_enriched_span_falls_back_when_registry_has_no_refinement() -> None:
    classify_span = DOMAIN.classifier(
        {"spans": {"a2a.server": {"kind": "server"}}}
    )

    assert classify_span(
        "SendMessage",
        "server",
        {"a2a.method.name": "SendMessage", "http.request.method": "POST"},
    ) == {"a2a.server"}


def test_the_registry_declares_the_a2a_span_types(model) -> None:
    assert model["spans"]["a2a.client"]["kind"] == "client"
    assert model["spans"]["a2a.server"]["kind"] == "server"
    assert model["spans"]["a2a.http.server"]["kind"] == "server"
    assert model["spans"]["a2a.grpc.server"]["kind"] == "server"


def test_a_span_without_an_operation_name_is_identified_by_its_attributes(
    classify_span,
) -> None:
    assert classify_span(
        "tool", "internal", {"gen_ai.tool.name": "get_weather"}
    ) == {"gen_ai.execute_tool"}


def test_the_operation_name_wins_over_identifying_attributes(
    classify_span,
) -> None:
    """An inference span holding gen_ai.agent.id is not an agent invocation."""
    classified = classify_span(
        "chat gpt-4",
        "client",
        {"gen_ai.operation.name": "chat", "gen_ai.agent.id": "a1"},
    )

    assert classified == {"gen_ai.client.inference"}


def test_span_kind_tells_the_two_invoke_agent_types_apart(
    classify_span,
) -> None:
    attributes = {"gen_ai.operation.name": "invoke_agent"}

    assert classify_span("", "client", attributes) == {
        "gen_ai.client.invoke_agent"
    }
    assert classify_span("", "internal", attributes) == {
        "gen_ai.invoke_agent.internal"
    }


def test_a_span_of_no_known_type_is_classified_as_nothing(
    classify_span,
) -> None:
    assert (
        classify_span("GET /", "client", {"http.request.method": "GET"})
        == set()
    )


def test_provider_attributes_are_not_coverage_of_the_type_they_refine(
    model,
) -> None:
    """openai.gen_ai.client.inference is a refinement, not part of the general type."""
    inference = model["spans"]["gen_ai.client.inference"]["attributes"]

    assert not [name for name in inference if name.startswith("openai.")]


def test_the_base_conventions_come_through(reduce_for) -> None:
    data = reduce_for(span_types=["gen_ai.client.inference"])

    assert {"gen_ai.operation.name", "gen_ai.request.model"} <= set(
        data["spans"]["gen_ai.client.inference"]
    )


def test_every_declared_metric_is_recordable(model, reduce_for) -> None:
    """Upstream hand-lists two of twelve; a coverage artifact wants them all."""
    declared = [
        name for name in model["metrics"] if name.startswith("gen_ai.")
    ]

    recorded = reduce_for(metrics=declared)["metrics"]

    assert set(recorded) == set(declared)
    assert "gen_ai.operation.name" in recorded["gen_ai.client.inference.duration"]


def test_every_declared_event_is_recordable(model, reduce_for) -> None:
    declared = [name for name in model["events"] if name.startswith("gen_ai.")]

    recorded = reduce_for(events=declared)["events"]

    assert set(recorded) == set(declared)
    assert "gen_ai.client.operation.exception" in recorded


def test_every_declared_entity_is_recordable(model, reduce_for) -> None:
    declared = [
        name for name in model.get("entities", {}) if name.startswith("gen_ai.")
    ]

    recorded = reduce_for(entities=declared)["entities"]

    assert set(recorded) == set(declared)
    for name in declared:
        assert "identity" in recorded[name]
        assert "description" in recorded[name]


@pytest.mark.parametrize(
    ("span_type", "kind", "attributes"),
    [
        ("gen_ai.inference.client", "client", {"gen_ai.operation.name": "chat"}),
        ("gen_ai.client.inference", "client", {"gen_ai.operation.name": "chat"}),
        ("gen_ai.embeddings.client", "client", {"gen_ai.operation.name": "embeddings"}),
        ("gen_ai.client.embeddings", "client", {"gen_ai.operation.name": "embeddings"}),
        ("gen_ai.invoke_agent.client", "client", {"gen_ai.operation.name": "invoke_agent"}),
        ("gen_ai.client.invoke_agent", "client", {"gen_ai.operation.name": "invoke_agent"}),
    ],
)
def test_spans_classify_into_the_type_name_the_registry_declares(
    span_type, kind, attributes
) -> None:
    model = {"spans": {span_type: {"kind": kind, "attributes": {}}}}

    assert DOMAIN.classifier(model)("", kind, attributes) == {span_type}


@pytest.mark.parametrize(
    "span_type", ["gen_ai.execute_tool.internal", "gen_ai.execute_tool"]
)
@pytest.mark.parametrize(
    "attributes",
    [
        {"gen_ai.operation.name": "execute_tool"},
        {"gen_ai.tool.name": "get_weather"},
        {"gen_ai.tool.call.id": "call_1"},
    ],
)
def test_tool_spans_classify_into_the_type_name_the_registry_declares(
    span_type, attributes
) -> None:
    model = {"spans": {span_type: {"kind": "internal", "attributes": {}}}}

    assert DOMAIN.classifier(model)("", "internal", attributes) == {span_type}


def test_renamed_client_agent_type_still_separates_from_internal() -> None:
    model = {
        "spans": {
            "gen_ai.client.invoke_agent": {"kind": "client", "attributes": {}},
            "gen_ai.invoke_agent.internal": {"kind": "internal", "attributes": {}},
        }
    }
    classify = DOMAIN.classifier(model)
    attributes = {"gen_ai.operation.name": "invoke_agent"}

    assert classify("", "client", attributes) == {"gen_ai.client.invoke_agent"}
    assert classify("", "internal", attributes) == {"gen_ai.invoke_agent.internal"}


@pytest.mark.parametrize(
    ("declared", "expected"),
    [
        ("gen_ai.invoke_workflow.internal", "gen_ai.invoke_workflow.internal"),
        ("gen_ai.invoke_agent.internal", "gen_ai.invoke_agent.internal"),
    ],
)
def test_a_workflow_is_an_agent_invocation_when_the_registry_has_no_workflow_type(
    declared, expected
) -> None:
    model = {
        "spans": {
            declared: {"kind": "internal"},
            "gen_ai.invoke_agent.internal": {"kind": "internal"},
        }
    }

    assert DOMAIN.classifier(model)(
        "", "internal", {"gen_ai.operation.name": "invoke_workflow"}
    ) == {expected}


@pytest.mark.parametrize(
    ("kind", "expected"),
    [("client", "gen_ai.retrieval.client"), ("internal", "gen_ai.retrieval")],
)
def test_span_kind_tells_the_two_retrieval_types_apart(kind, expected) -> None:
    model = {
        "spans": {
            "gen_ai.retrieval.client": {"kind": "client"},
            "gen_ai.retrieval": {"kind": "internal"},
        }
    }

    assert DOMAIN.classifier(model)(
        "", kind, {"gen_ai.operation.name": "retrieval"}
    ) == {expected}


@pytest.mark.parametrize(
    ("kind", "attributes", "expected"),
    [
        ("internal", {"gen_ai.retrieval.top_k": 5}, "gen_ai.retrieval"),
        ("client", {"gen_ai.retrieval.top_k": 5}, "gen_ai.retrieval.client"),
        ("client", {"gen_ai.data_source.id": "docs"}, "gen_ai.retrieval.client"),
    ],
)
def test_retrieval_without_an_operation_name_uses_retrieval_attributes(
    classify_span, kind, attributes, expected
) -> None:
    assert classify_span("", kind, attributes) == {expected}


@pytest.mark.parametrize(
    ("kind", "span_type"),
    [
        ("internal", "gen_ai.invoke_agent.internal"),
        ("client", "gen_ai.client.invoke_agent"),
    ],
)
def test_agent_with_data_source_is_not_retrieval(
    classify_span, kind, span_type
) -> None:
    assert classify_span(
        "invoke_agent docs",
        kind,
        {
            "gen_ai.agent.name": "docs",
            "gen_ai.data_source.id": "index",
            "error.type": "TimeoutError",
        },
    ) == {span_type}


def _candidates(model, operation, kind):
    return span_types(model).policy["operations"][operation][kind]


def test_refinements_come_before_their_base(model) -> None:
    types = [c["type"] for c in _candidates(model, "chat", "client")]

    assert types[-1] == "gen_ai.client.inference"
    assert "anthropic.gen_ai.client.inference" in types[:-1]


def test_provider_refinements_match_on_the_provider_name(model) -> None:
    matches = {
        c["type"]: c.get("match")
        for c in _candidates(model, "fetch_response", "client")
    }

    assert matches == {
        "openai.fetch_response.client": {"provider": "openai"},
        "gen_ai.fetch_response.client": None,
    }


def test_a_command_is_tried_before_reading_a_skill_resource(model) -> None:
    types = [c["type"] for c in _candidates(model, "execute_tool", "internal")]

    assert types.index("gen_ai.execute_tool.command") < types.index(
        "gen_ai.execute_tool.read_skill_resource"
    )


def test_a_type_without_name_templates_falls_back_to_ours(model) -> None:
    (retrieval,) = _candidates(model, "retrieval", "client")

    assert [t["attributes"] for t in retrieval["name"]] == [
        ["gen_ai.operation.name", "gen_ai.data_source.id"],
        ["gen_ai.operation.name"],
    ]
    assert retrieval["name"][0]["pattern"] == (
        "{gen_ai.operation.name} {gen_ai.data_source.id}"
    )
    assert retrieval["name"][0]["parts"][1] == {"type": "literal", "value": " "}


def test_invoke_agent_conditionals_are_expected_on_the_internal_span_only() -> None:
    model = {
        "spans": {
            "gen_ai.invoke_agent.internal": {
                "kind": "internal",
                "attributes": {
                    "gen_ai.usage.input_tokens": "recommended_conditional",
                    "gen_ai.response.id": "recommended",
                    "gen_ai.request.temperature": "recommended",
                },
            }
        }
    }

    (agent,) = _candidates(model, "invoke_agent", "internal")
    (workflow,) = _candidates(model, "invoke_workflow", "internal")

    assert agent["expected"] == ["gen_ai.response.id", "gen_ai.usage.input_tokens"]
    assert workflow["expected"] == ["gen_ai.response.id"]


def test_azure_refinement_matches_azure_ai_inference_only(model) -> None:
    matches = {
        c["type"]: c.get("match") for c in _candidates(model, "chat", "client")
    }

    assert matches["azure.ai.gen_ai.client.inference"] == {
        "provider": "azure.ai.inference"
    }


def test_a_known_operation_without_a_declared_type_is_not_guessed() -> None:
    classify = DOMAIN.classifier(
        {"spans": {"gen_ai.invoke_agent.internal": {"kind": "internal"}}}
    )

    assert (
        classify(
            "plan weather",
            "internal",
            {"gen_ai.operation.name": "plan", "gen_ai.agent.name": "weather"},
        )
        == set()
    )


def test_a_workflow_name_identifies_a_folded_workflow() -> None:
    classify = DOMAIN.classifier(
        {"spans": {"gen_ai.invoke_agent.internal": {"kind": "internal"}}}
    )

    assert classify("", "internal", {"gen_ai.workflow.name": "pipeline"}) == {
        "gen_ai.invoke_agent.internal"
    }


def test_a_workflow_name_prefers_a_declared_workflow_type() -> None:
    classify = DOMAIN.classifier(
        {
            "spans": {
                "gen_ai.invoke_workflow.internal": {"kind": "internal"},
                "gen_ai.invoke_agent.internal": {"kind": "internal"},
            }
        }
    )

    assert classify("", "internal", {"gen_ai.workflow.name": "pipeline"}) == {
        "gen_ai.invoke_workflow.internal"
    }


# Span types and operation names from semantic-conventions-genai#877 and #878.
@pytest.mark.parametrize(
    ("span_type", "kind", "operations"),
    [
        ("gen_ai.client.inference", "client", ("text_completion", "complete_text")),
        ("gen_ai.client.embedding", "client", ("embeddings", "embed")),
        ("gen_ai.tool.call", "internal", ("execute_tool", "call_tool")),
        ("gen_ai.client.fetch_response", "client", ("fetch_response",)),
        ("gen_ai.client.response.fetch", "client", ("fetch_response",)),
        (
            "gen_ai.client.realtime_inference",
            "client",
            ("realtime_inference", "generate_realtime"),
        ),
        ("gen_ai.user_speech", "internal", ("user_speech", "capture_speech")),
        ("gen_ai.client.retrieval", "client", ("retrieval", "retrieve")),
        ("gen_ai.client.memory", "client", ("search_memory",)),
        ("gen_ai.client.agent.management", "client", ("create_agent",)),
        ("gen_ai.agent.planning", "internal", ("plan",)),
        ("gen_ai.client.agent.invocation", "client", ("invoke_agent",)),
        ("gen_ai.agent.invocation", "internal", ("invoke_agent", "invoke_workflow")),
    ],
)
def test_renamed_span_types_classify_by_old_and_new_operation_names(
    span_type, kind, operations
) -> None:
    classify = DOMAIN.classifier({"spans": {span_type: {"kind": kind}}})

    for operation in operations:
        assert classify("", kind, {"gen_ai.operation.name": operation}) == {
            span_type
        }


@pytest.mark.parametrize("method", ["mcp.method.name", "a2a.method.name"])
@pytest.mark.parametrize("kind", ["client", "server"])
def test_protocol_span_types_with_an_operation_suffix_are_recognised(
    method, kind
) -> None:
    span_type = f"{method.split('.')[0]}.{kind}.operation"
    classify = DOMAIN.classifier({"spans": {span_type: {"kind": kind}}})

    assert classify("", kind, {method: "tools/call"}) == {span_type}


def test_renamed_agent_invocation_types_separate_by_kind() -> None:
    model = {
        "spans": {
            "gen_ai.client.agent.invocation": {"kind": "client"},
            "gen_ai.agent.invocation": {"kind": "internal"},
        }
    }
    classify = DOMAIN.classifier(model)
    attributes = {"gen_ai.agent.name": "weather"}

    assert classify("", "client", attributes) == {"gen_ai.client.agent.invocation"}
    assert classify("", "internal", attributes) == {"gen_ai.agent.invocation"}


def test_tool_refinements_follow_a_renamed_base() -> None:
    model = {
        "spans": {
            "gen_ai.tool.call": {
                "kind": "internal",
                "refinements": {"gen_ai.tool.call.command": {}},
            },
            "gen_ai.tool.call.command": {"kind": "internal"},
        }
    }

    command, base = _candidates(model, "call_tool", "internal")

    assert command["type"] == "gen_ai.tool.call.command"
    assert "process.executable.name" in command["match"]["any_present"]
    assert base["type"] == "gen_ai.tool.call"


def test_invoke_agent_conditionals_apply_to_the_renamed_internal_span() -> None:
    model = {
        "spans": {
            "gen_ai.agent.invocation": {
                "kind": "internal",
                "attributes": {"gen_ai.usage.input_tokens": "recommended_conditional"},
            }
        }
    }

    (agent,) = _candidates(model, "invoke_agent", "internal")

    assert agent["expected"] == ["gen_ai.usage.input_tokens"]


@pytest.mark.parametrize(
    ("refinement", "provider"),
    [
        ("openai.client.inference", "openai"),
        ("azure.ai.client.inference", "azure.ai.inference"),
    ],
)
def test_provider_refinements_follow_the_renamed_ids(refinement, provider) -> None:
    model = {
        "spans": {
            "gen_ai.client.inference": {
                "kind": "client",
                "refinements": {refinement: {}},
            },
            refinement: {"kind": "client"},
        }
    }

    refined, _ = _candidates(model, "chat", "client")

    assert refined["match"] == {"provider": provider}


def test_tool_refinements_match_under_any_base_alias() -> None:
    model = {
        "spans": {
            "gen_ai.execute_tool.internal": {
                "kind": "internal",
                "refinements": {"gen_ai.execute_tool.command": {}},
            },
            "gen_ai.execute_tool.command": {"kind": "internal"},
        }
    }

    command, base = _candidates(model, "execute_tool", "internal")

    assert command["type"] == "gen_ai.execute_tool.command"
    assert "process.executable.name" in command["match"]["any_present"]
    assert base["type"] == "gen_ai.execute_tool.internal"


def test_the_openai_fetch_refinement_follows_the_renamed_base() -> None:
    model = {
        "spans": {
            "gen_ai.client.fetch_response": {
                "kind": "client",
                "refinements": {"openai.gen_ai.client.fetch_response": {}},
            },
            "openai.gen_ai.client.fetch_response": {"kind": "client"},
        }
    }

    refined, _ = _candidates(model, "fetch_response", "client")

    assert refined["match"] == {"provider": "openai"}

