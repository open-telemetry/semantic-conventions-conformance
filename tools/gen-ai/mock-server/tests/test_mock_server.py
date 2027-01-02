# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Every blueprint answers, and answers the same way twice.

Scenarios depend on the responses being deterministic — that is what replaces
cassette replay — so each case asserts the shape a scenario reads, not just a
200.
"""

import base64
import io
import json
import re
import wave
from concurrent.futures import ThreadPoolExecutor
from datetime import date, time
from email.utils import parseaddr
from threading import Barrier
from urllib.parse import urlparse
from uuid import UUID

import pytest
from aws_event_stream import aws_events
from flask.testing import FlaskClient
from stream_text import join_fragmented_text
from tool_call_stream import streamed_tool_calls

from genai_mock_server import (
    anthropic_agents,
    app,
    bedrock_agent,
    mistral_agents,
    openai,
)

with io.BytesIO() as audio_buffer:
    with wave.open(audio_buffer, "wb") as audio_file:
        audio_file.setnchannels(1)
        audio_file.setsampwidth(2)
        audio_file.setframerate(16000)
        audio_file.writeframes(b"\x00\x00" * 16000)
    WAV_AUDIO = base64.b64encode(audio_buffer.getvalue()).decode("ascii")

PNG_IMAGE = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGNg"
    "YGAAAAAEAAH2FzhVAAAAAElFTkSuQmCC"
)
GEMINI_EMBEDDING_MODEL = "models/gemini-embedding-001"
PORTLAND_FORECAST_SCHEMA = {
    "type": "object",
    "properties": {
        "location": {"type": "string", "enum": ["Portland"]},
        "temperature": {"type": "integer", "enum": [17]},
    },
    "required": ["location", "temperature"],
    "additionalProperties": False,
}

# Inference-style endpoints: same request in, same bytes out.
ENDPOINTS = [
    (
        "openai-chat",
        "post",
        "/v1/chat/completions",
        {"model": "gpt-4o-mini", "messages": [{"role": "user", "content": "hi"}]},
    ),
    (
        "openai-chat-json-schema",
        "post",
        "/v1/chat/completions",
        {
            "model": "gpt-4o-mini",
            "messages": [{"role": "user", "content": "hi"}],
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "forecast",
                    "schema": {
                        "type": "object",
                        "properties": {
                            "location": {"type": "string"},
                            "temperature": {"type": "integer"},
                        },
                    },
                },
            },
        },
    ),
    (
        "openai-embeddings",
        "post",
        "/v1/embeddings",
        {"model": "text-embedding-3-small", "input": "hi"},
    ),
    (
        "openai-embeddings-batched",
        "post",
        "/v1/embeddings",
        {"model": "text-embedding-3-small", "input": ["one", "two"]},
    ),
    (
        "bedrock-converse-tool-use",
        "post",
        "/model/anthropic.claude-v2/converse",
        {
            "messages": [{"role": "user", "content": [{"text": "hi"}]}],
            "toolConfig": {
                "tools": [
                    {
                        "toolSpec": {
                            "name": "get_current_weather",
                            "inputSchema": {
                                "json": {
                                    "type": "object",
                                    "properties": {
                                        "location": {"type": "string"}
                                    },
                                    "required": ["location"],
                                }
                            },
                        }
                    }
                ]
            },
        },
    ),
    (
        "openai-responses",
        "post",
        "/v1/responses",
        {"model": "gpt-4o-mini", "input": "hi"},
    ),
    (
        "anthropic",
        "post",
        "/v1/messages",
        {
            "model": "claude-sonnet-4-20250514",
            "max_tokens": 1024,
            "messages": [{"role": "user", "content": "hi"}],
        },
    ),
    (
        "google-genai-interaction-get",
        "get",
        "/v1beta/interactions/interaction-fetch-1",
        None,
    ),
    (
        "google-genai-interaction-create",
        "post",
        "/v1beta/interactions",
        {"model": "gemini-2.5-flash", "input": "hi"},
    ),
    (
        "google-genai",
        "post",
        "/v1beta/models/gemini-2.5-flash:generateContent",
        {"contents": [{"role": "user", "parts": [{"text": "hi"}]}]},
    ),
    # google-genai 3 defaults to the v1 API version.
    (
        "google-genai-v1-interaction-get",
        "get",
        "/v1/interactions/interaction-fetch-1",
        None,
    ),
    (
        "google-genai-v1-interaction-create",
        "post",
        "/v1/interactions",
        {"model": "gemini-2.5-flash", "input": "hi"},
    ),
    (
        "google-genai-v1",
        "post",
        "/v1/models/gemini-2.5-flash:generateContent",
        {"contents": [{"role": "user", "parts": [{"text": "hi"}]}]},
    ),
    (
        "bedrock",
        "post",
        "/model/amazon.titan-text-express-v1/converse",
        {"messages": [{"role": "user", "content": [{"text": "hi"}]}]},
    ),
    (
        "bedrock-invoke",
        "post",
        "/model/amazon.titan-text-express-v1/invoke",
        {"inputText": "hi"},
    ),
    (
        "bedrock-invoke-anthropic",
        "post",
        "/model/anthropic.claude-3-5-sonnet-20240620-v1:0/invoke",
        {
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 32,
            "messages": [{"role": "user", "content": "hi"}],
        },
    ),
    (
        "bedrock-invoke-llama",
        "post",
        "/model/meta.llama3-8b-instruct-v1:0/invoke",
        {"prompt": "hi", "max_gen_len": 32},
    ),
    (
        "bedrock-invoke-embeddings",
        "post",
        "/model/amazon.titan-embed-text-v1/invoke",
        {"inputText": "hi"},
    ),
    (
        "bedrock-invoke-stream",
        "post",
        "/model/amazon.titan-text-express-v1/invoke-with-response-stream",
        {"inputText": "hi"},
    ),
    (
        "bedrock-invoke-stream-llama",
        "post",
        "/model/meta.llama3-8b-instruct-v1:0/invoke-with-response-stream",
        {"prompt": "hi", "max_gen_len": 32},
    ),
    (
        "cohere",
        "post",
        "/v2/chat",
        {"model": "command-r", "messages": [{"role": "user", "content": "hi"}]},
    ),
    (
        "cohere-embed",
        "post",
        "/v2/embed",
        {
            "model": "embed-v4.0",
            "texts": ["hi", "there"],
            "input_type": "search_document",
            "embedding_types": ["float"],
        },
    ),
    (
        "mistral-chat",
        "post",
        "/mistral/v1/chat/completions",
        {
            "model": "mistral-small-latest",
            "messages": [{"role": "user", "content": "hi"}],
        },
    ),
    (
        "mistral-embeddings",
        "post",
        "/mistral/v1/embeddings",
        {"model": "mistral-embed", "input": ["hi", "there"]},
    ),
    (
        "ollama-chat",
        "post",
        "/api/chat",
        {
            "model": "llama3.2",
            "messages": [{"role": "user", "content": "hi"}],
            "stream": False,
        },
    ),
    (
        "ollama-embed",
        "post",
        "/api/embed",
        {"model": "nomic-embed-text", "input": ["hi", "there"]},
    ),
    ("bedrock-agentcore-get-evaluator", "get", "/evaluators/eval-mock-0123456789", None),
    (
        "bedrock-agentcore-evaluate",
        "post",
        "/evaluations/evaluate/eval-mock-0123456789",
        {
            "evaluationInput": {
                "sessionSpans": [
                    {
                        "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
                        "attributes": {"session.id": "session-001"},
                    }
                ]
            }
        },
    ),
]

# Resource-creating endpoints mint a fresh id per call, so only the shape is
# stable. Kept separate rather than loosening the assertion above.
CREATE_ENDPOINTS = [
    ("bedrock-agent", "put", "/agents/", {"agentName": "mock-agent"}),
    (
        "bedrock-agentcore",
        "post",
        "/memories/create",
        {"name": "mock_memory", "eventExpiryDuration": 30},
    ),
    ("openai-assistants", "post", "/v1/assistants", {"model": "gpt-4o-mini"}),
    ("openai-assistants-list-runs", "get", "/v1/threads/thread-mock-001/runs", None),
]


@pytest.fixture(name="client")
def _client():
    return app.test_client()


def test_health(client):
    assert client.get("/health").json == {"status": "ok"}


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [case[1:] for case in ENDPOINTS],
    ids=[case[0] for case in ENDPOINTS],
)
def test_endpoint_answers_deterministically(client, method, path, body):
    first = getattr(client, method)(path, json=body)
    assert first.status_code == 200, first.data

    second = getattr(client, method)(path, json=body)
    assert second.status_code == 200
    assert first.get_data() == second.get_data()


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [case[1:] for case in CREATE_ENDPOINTS],
    ids=[case[0] for case in CREATE_ENDPOINTS],
)
def test_create_endpoint_answers_with_a_stable_shape(client, method, path, body):
    first = getattr(client, method)(path, json=body)
    assert first.status_code < 300, first.data

    second = getattr(client, method)(path, json=body)
    assert second.status_code == first.status_code
    assert first.json.keys() == second.json.keys()


def _replay_agent_creates(client, monkeypatch, provider, path, *bodies):
    def create():
        monkeypatch.setattr(provider, "_AGENTS", {})
        responses = [client.post(path, json=body) for body in bodies]
        assert all(response.status_code == 200 for response in responses)
        return responses

    responses = create()
    assert [response.data for response in responses] == [response.data for response in create()]
    return [response.json for response in responses]


def test_mistral_agent_creation_preserves_configuration_and_increments_ids(client, monkeypatch):
    body = {
        "name": "weather-agent",
        "model": "mistral-medium-latest",
        "instructions": "Report the weather.",
        "description": "Weather assistant",
        "tools": [{"type": "web_search"}],
        "completion_args": {"temperature": 0.2},
        "handoffs": ["weather-specialist"],
        "metadata": {"purpose": "test"},
    }
    agents = _replay_agent_creates(
        client, monkeypatch, mistral_agents, "/mistral/v1/agents",
        {"model": body["model"]}, body, body,
    )
    assert [agent["id"] for agent in agents] == ["ag_mock_001", "ag_mock_002", "ag_mock_003"]
    for agent in agents:
        assert agent["object"] == "agent"
        assert agent["version"] == 0
        assert agent["versions"] == [0]
    default, *configured = agents
    assert default["model"] == body["model"]
    assert default["name"] == "unnamed-agent"
    assert default["tools"] == []
    for key in ("instructions", "description", "completion_args", "handoffs", "metadata"):
        assert default[key] is None
    for agent in configured:
        assert {key: agent[key] for key in body} == body


@pytest.mark.parametrize(
    "model",
    ["claude-sonnet-4-20250514", {"id": "claude-sonnet-4-20250514", "temperature": 0.2}],
    ids=["scalar-model", "dictionary-model"],
)
def test_anthropic_agent_creation_preserves_configuration_and_increments_ids(client, monkeypatch, model):
    body = {
        "name": "weather-agent",
        "model": model,
        "description": "Weather assistant",
        "system": "Report the weather.",
        "tools": [{"name": "get_weather", "input_schema": {"type": "object"}}],
        "skills": [{"id": "weather-skill"}],
        "mcp_servers": [{"name": "weather-server"}],
        "metadata": {"purpose": "test"},
    }
    expected = {**body, "model": model if isinstance(model, dict) else {"id": model}}
    agents = _replay_agent_creates(
        client, monkeypatch, anthropic_agents, "/v1/agents",
        {"model": model}, body, body,
    )
    assert [agent["id"] for agent in agents] == ["agent_mock_001", "agent_mock_002", "agent_mock_003"]
    for agent in agents:
        assert agent["type"] == "agent"
        assert agent["version"] == 1
    default, *configured = agents
    assert default["model"] == expected["model"]
    assert default["name"] == "unnamed-agent"
    assert default["description"] is None
    assert default["system"] is None
    assert default["metadata"] == {}
    for key in ("tools", "skills", "mcp_servers"):
        assert default[key] == []
    for agent in configured:
        assert {key: agent[key] for key in body} == expected


def _post_deterministically(client, path, body, *, headers=None):
    response = client.post(path, json=body, headers=headers)
    assert response.status_code == 200
    assert client.post(path, json=body, headers=headers).data == response.data
    return response


def _openai_tool(name):
    return {"type": "function", "function": {"name": name}}


def test_chat_numbers_tool_calls_across_an_agent_handoff(client):
    """Each turn of a handoff gets its own call id, and the run ends once every tool replied."""
    first = client.post(
        "/v1/chat/completions",
        json={
            "model": "gpt-4o-mini",
            "messages": [{"role": "user", "content": "weather in Seattle?"}],
            "tools": [_openai_tool("transfer_to_specialist")],
        },
    )
    call = first.json["choices"][0]["message"]["tool_calls"][0]
    assert call["id"] == "call_mock_001"
    assert call["function"]["name"] == "transfer_to_specialist"

    handoff = [
        {"role": "user", "content": "weather in Seattle?"},
        {"role": "assistant", "tool_calls": [call]},
        {"role": "tool", "tool_call_id": call["id"], "content": "transferred"},
    ]
    second = client.post(
        "/v1/chat/completions",
        json={
            "model": "gpt-4o-mini",
            "messages": handoff,
            "tools": [_openai_tool("get_weather")],
        },
    )
    weather_call = second.json["choices"][0]["message"]["tool_calls"][0]
    assert weather_call["id"] == "call_mock_002"
    assert weather_call["function"]["name"] == "get_weather"

    answered = handoff + [
        {"role": "assistant", "tool_calls": [weather_call]},
        {
            "role": "tool",
            "tool_call_id": weather_call["id"],
            "content": "70 degrees",
        },
    ]
    third = client.post(
        "/v1/chat/completions",
        json={
            "model": "gpt-4o-mini",
            "messages": answered,
            "tools": [_openai_tool("get_weather")],
        },
    )
    assert "tool_calls" not in third.json["choices"][0]["message"]
    assert third.json["choices"][0]["finish_reason"] == "stop"


def test_streaming_chat_numbers_tool_calls_the_same_way(client):
    response = client.post(
        "/v1/chat/completions",
        json={
            "model": "gpt-4o-mini",
            "messages": [
                {"role": "user", "content": "weather in Seattle?"},
                {
                    "role": "assistant",
                    "tool_calls": [
                        {
                            "id": "call_mock_001",
                            "type": "function",
                            "function": {
                                "name": "transfer_to_specialist",
                                "arguments": "{}",
                            },
                        }
                    ],
                },
                {
                    "role": "tool",
                    "tool_call_id": "call_mock_001",
                    "content": "transferred",
                },
            ],
            "tools": [_openai_tool("get_weather")],
            "stream": True,
        },
    )
    calls = [
        call
        for line in response.get_data(as_text=True).splitlines()
        if line.startswith("data: ") and line != "data: [DONE]"
        for call in json.loads(line[len("data: ") :])["choices"][0]["delta"].get(
            "tool_calls", []
        )
    ]
    assert calls[0]["id"] == "call_mock_002"
    assert calls[0]["function"]["name"] == "get_weather"


ANSWERED_TOOL_CALL = [
    {"role": "user", "content": "weather in Seattle?"},
    {
        "role": "assistant",
        "tool_calls": [
            {
                "id": "call_mock_001",
                "type": "function",
                "function": {"name": "get_weather", "arguments": "{}"},
            }
        ],
    },
    {"role": "tool", "tool_call_id": "call_mock_001", "content": "70 degrees"},
    {"role": "assistant", "content": "It is 70 degrees."},
    {"role": "user", "content": "and in Portland?"},
]


@pytest.mark.parametrize("optional_fields", [{}, {"tool_calls": None}])
def test_chat_calls_the_same_tool_again_in_a_later_turn(client, optional_fields):
    """A completed call does not exhaust the tool: a new user turn calls it again."""
    messages = list(ANSWERED_TOOL_CALL)
    messages[-2] = {**messages[-2], **optional_fields}
    response = client.post(
        "/v1/chat/completions",
        json={
            "model": "gpt-4o-mini",
            "messages": messages,
            "tools": [_openai_tool("get_weather")],
        },
    )
    call = response.json["choices"][0]["message"]["tool_calls"][0]
    assert call["function"]["name"] == "get_weather"
    assert call["id"] == "call_mock_002"


def _later_turn_tool_response(client, path):
    return client.post(
        path,
        json={
            "model": "mock-model",
            "messages": ANSWERED_TOOL_CALL,
            "tools": [_openai_tool("get_weather")],
            "stream": False,
        },
    )


def test_mistral_calls_a_tool_again_in_a_later_turn(client):
    response = _later_turn_tool_response(client, "/mistral/v1/chat/completions")
    assert response.json["choices"][0]["message"]["tool_calls"]


def test_cohere_calls_a_tool_again_in_a_later_turn(client):
    response = _later_turn_tool_response(client, "/v2/chat")
    assert response.json["message"]["tool_calls"]


def test_ollama_calls_a_tool_again_in_a_later_turn(client):
    response = _later_turn_tool_response(client, "/api/chat")
    assert response.json["message"]["tool_calls"]


def test_responses_calls_the_same_tool_again_in_a_later_turn(client):
    """The Responses input carries its own turns; a new one re-arms the tool."""
    response = client.post(
        "/v1/responses",
        json={
            "model": "gpt-4o-mini",
            "tools": [{"type": "function", "name": "get_weather"}],
            "input": [
                {"type": "message", "role": "user", "content": "weather in Seattle?"},
                {
                    "type": "function_call",
                    "name": "get_weather",
                    "call_id": "call_mock_001",
                    "arguments": "{}",
                },
                {
                    "type": "function_call_output",
                    "call_id": "call_mock_001",
                    "output": "70 degrees",
                },
                {"type": "message", "role": "assistant", "content": "It is 70."},
                {"type": "message", "role": "user", "content": "and in Portland?"},
            ],
        },
    )
    call = response.json["output"][0]
    assert call["type"] == "function_call"
    assert call["name"] == "get_weather"
    assert call["call_id"] == "call_mock_002"


@pytest.mark.parametrize("endpoint", ["/v1/responses", "/openai/v1/responses"])
def test_responses_preserve_instructions_on_creation_and_retrieval(client, endpoint):
    body = {"model": "gpt-4o-mini", "input": "weather in Seattle?"}
    responses = []
    for instructions in (
        "Report temperatures in Celsius and answer in French.",
        "Report temperatures in Fahrenheit and answer in English.",
    ):
        response = _post_deterministically(
            client, endpoint, {**body, "instructions": instructions},
        ).json
        assert response["instructions"] == instructions
        responses.append(response)

    first, second = responses
    assert first["id"] != second["id"]
    for response in responses:
        retrieved = client.get(f"{endpoint}/{response['id']}")
        assert retrieved.status_code == 200
        assert retrieved.json["instructions"] == response["instructions"]


@pytest.mark.parametrize("endpoint", ["/v1/responses", "/openai/v1/responses"])
@pytest.mark.parametrize("tool_called", [False, True])
@pytest.mark.parametrize(
    "store_option", [{}, {"store": True}], ids=["default", "explicit"]
)
def test_responses_preserve_stored_tools(client, endpoint, tool_called, store_option):
    tools = [
        {
            "type": "function",
            "name": "get_weather",
            "description": "Get the weather for a location.",
            "parameters": {
                "type": "object",
                "properties": {"location": {"type": "string"}},
                "required": ["location"],
                "additionalProperties": False,
            },
            "strict": True,
        },
        {"type": "function", "name": "get_time", "parameters": {"type": "object"}},
    ]
    request_input = [{"role": "user", "content": "weather in Seattle?"}]
    if tool_called:
        request_input += [
            {
                "type": "function_call",
                "name": "get_weather",
                "call_id": "call_mock_001",
                "arguments": '{"location": "Seattle"}',
            },
            {
                "type": "function_call_output",
                "call_id": "call_mock_001",
                "output": "70 degrees",
            },
        ]
    body = {
        "model": "gpt-4.1",
        "input": request_input,
        "tools": tools,
        **store_option,
    }
    response = client.post(endpoint, json=body)
    assert response.status_code == 200
    result = response.json
    assert result["tools"] == tools
    assert result["model"] == "gpt-4.1"
    assert result["output"][0]["type"] == ("message" if tool_called else "function_call")
    if not tool_called:
        assert result["output"][0]["name"] == "get_weather"
    other = client.post(endpoint, json={**body, "tools": []})
    assert other.status_code == 200
    assert result["id"] != other.json["id"]
    retrieved = client.get(f"{endpoint}/{result['id']}")
    assert retrieved.status_code == 200
    assert retrieved.json == result
    assert client.get(f"{endpoint}/{other.json['id']}").json == other.json
    assert response.data == client.post(endpoint, json=body).data


@pytest.mark.parametrize(
    "other_request",
    [
        {"tools": [{"type": "function", "name": "get_time"}]},
        {"model": "gpt-4.1"},
        {"input": "weather in Portland?"},
    ],
)
def test_stored_function_responses_do_not_overwrite_each_other(client, other_request):
    body = {
        "model": "gpt-4o-mini",
        "input": "weather in Seattle?",
        "tools": [{"type": "function", "name": "get_weather"}],
        "store": True,
    }
    other_body = {**body, **other_request}
    first = client.post("/v1/responses", json=body)
    second = client.post("/v1/responses", json=other_body)
    assert first.status_code == second.status_code == 200
    assert first.json["id"] != second.json["id"]
    for response in (first, second):
        retrieved = client.get(f"/v1/responses/{response.json['id']}")
        assert retrieved.status_code == 200
        assert retrieved.json == response.json
    assert first.data == client.post(
        "/v1/responses",
        data=json.dumps(body),
        content_type="application/json",
    ).data
    assert second.data == client.post("/v1/responses", json=other_body).data


def test_stored_function_responses_preserve_argument_order(client):
    responses = []
    for property_names in (["location", "unit"], ["unit", "location"]):
        body = {
            "model": "gpt-4o-mini",
            "input": "weather in Seattle?",
            "tools": [
                {
                    "type": "function",
                    "name": "get_weather",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            name: {"type": "string"} for name in property_names
                        },
                    },
                }
            ],
            "store": True,
        }
        response = client.post(
            "/v1/responses",
            data=json.dumps(body),
            content_type="application/json",
        )
        assert response.status_code == 200
        assert response.data == client.post(
            "/v1/responses",
            data=json.dumps(body),
            content_type="application/json",
        ).data
        responses.append(response)
    first, second = responses
    assert first.json["output"][0]["arguments"] != second.json["output"][0]["arguments"]
    assert first.json["id"] != second.json["id"]
    for response in responses:
        retrieved = client.get(f"/v1/responses/{response.json['id']}")
        assert retrieved.status_code == 200
        assert retrieved.json == response.json


@pytest.mark.parametrize("endpoint", ["/v1/responses", "/openai/v1/responses"])
@pytest.mark.parametrize(
    ("request_input", "status", "expected_text"),
    [
        ("hi", "completed", "This is a response from the mock server."),
        (
            "[MOCK_INCOMPLETE] hi",
            "incomplete",
            "This is a partial response from the mock server.",
        ),
    ],
    ids=["completed", "incomplete"],
)
def test_responses_stream_message_lifecycle(
    client, endpoint, request_input, status, expected_text
):
    response = _post_deterministically(client, endpoint, {
        "model": "gpt-4o-mini", "input": request_input, "stream": True, "store": False,
    })
    events = [
        json.loads(_sse_value(block, "data")) for block in _sse_blocks(response)
    ]
    (
        created, in_progress, item_added, part_added, *deltas,
        text_done, part_done, item_done, finished,
    ) = events
    assert [event["type"] for event in events] == [
        "response.created",
        "response.in_progress",
        "response.output_item.added",
        "response.content_part.added",
        *["response.output_text.delta"] * len(deltas),
        "response.output_text.done",
        "response.content_part.done",
        "response.output_item.done",
        f"response.{status}",
    ]
    assert [event["sequence_number"] for event in events] == list(range(len(events)))

    terminal = finished["response"]
    assert terminal["id"]
    assert terminal["status"] == status
    usage = terminal["usage"]
    assert usage["input_tokens"] > 0
    assert usage["output_tokens"] > 0
    assert usage["total_tokens"] == usage["input_tokens"] + usage["output_tokens"]
    (item,) = terminal["output"]
    assert item["id"]
    assert item["type"] == "message"
    assert item["role"] == "assistant"
    assert item["status"] == status
    part = {"type": "output_text", "text": expected_text, "annotations": []}
    assert item["content"] == [part]

    for event in (created, in_progress):
        snapshot = event["response"]
        assert snapshot["id"] == terminal["id"]
        assert snapshot["status"] == "in_progress"
        assert snapshot["output"] == []
        assert snapshot["usage"] is None
    assert item_added["output_index"] == 0
    assert item_added["item"] == {**item, "status": "in_progress", "content": []}
    for event in (part_added, *deltas, text_done, part_done):
        assert event["item_id"] == item["id"]
        assert event["output_index"] == 0
        assert event["content_index"] == 0
    assert part_added["part"] == {**part, "text": ""}
    # The mock's last word delta may carry a trailing space.
    assert join_fragmented_text(
        [event["delta"] for event in deltas]
    ).removesuffix(" ") == expected_text
    assert text_done["text"] == expected_text
    assert part_done["part"] == part
    assert item_done["output_index"] == 0
    assert item_done["item"] == item


@pytest.mark.parametrize("background", [False, True])
@pytest.mark.parametrize(
    "store_option", [{}, {"store": True}], ids=["default", "explicit"]
)
def test_responses_streams_preserve_stored_tools(client, background, store_option):
    tools = [{"type": "function", "name": "get_weather"}]
    response = client.post(
        "/v1/responses",
        json={
            "model": "gpt-4o-mini",
            "input": [
                {"role": "user", "content": "weather?"},
                {
                    "type": "function_call",
                    "name": "get_weather",
                    "call_id": "call_mock_001",
                    "arguments": "{}",
                },
                {
                    "type": "function_call_output",
                    "call_id": "call_mock_001",
                    "output": "70 degrees",
                },
            ],
            "tools": tools,
            "stream": True,
            "background": background,
            **store_option,
        },
    )
    assert response.status_code == 200
    assert response.mimetype == "text/event-stream"
    events = [
        json.loads(line[len("data: ") :])
        for line in response.get_data(as_text=True).splitlines()
        if line.startswith("data: ")
    ]
    created = events[0]["response"]
    assert created["tools"] == tools
    other = client.post(
        "/v1/responses",
        json={"model": "gpt-4o-mini", "input": "hi", "tools": [], "store": True},
    )
    assert other.status_code == 200
    assert created["id"] != other.json["id"]
    retrieved = client.get(f"/v1/responses/{created['id']}")
    assert retrieved.status_code == 200
    assert retrieved.json["tools"] == tools
    assert client.get(f"/v1/responses/{other.json['id']}").json == other.json
    if background:
        assert events[-1]["type"] == "response.in_progress"
        resumed = client.get(
            f"/v1/responses/{created['id']}?stream=true&starting_after=1"
        )
        assert resumed.status_code == 200
        completed = json.loads(resumed.get_data(as_text=True).splitlines()[0][len("data: ") :])
        assert completed["type"] == "response.completed"
        assert completed["sequence_number"] == 2
        assert completed["response"] == retrieved.json
    else:
        assert events[-1]["type"] == "response.completed"
        assert events[-1]["response"] == retrieved.json


@pytest.mark.parametrize(
    "options",
    [
        {"tools": [{"type": "function", "name": "get_weather"}]},
        {"tools": [{"type": "web_search"}]},
        {},
        {"stream": True},
    ],
    ids=["function-call", "web-search", "message", "stream"],
)
def test_responses_can_opt_out_of_storage(client, options):
    response = client.post(
        "/v1/responses",
        json={"model": "gpt-4.1", "input": "hi", "store": False, **options},
    )
    assert response.status_code == 200
    if options.get("stream"):
        event = json.loads(response.data.splitlines()[0].removeprefix(b"data: "))
        created = event["response"]
    else:
        created = response.json
    assert created["model"] == "gpt-4.1"
    assert created["tools"] == options.get("tools", [])

    url = f"/v1/responses/{created['id']}"
    retrieved = client.get(url)
    assert retrieved.status_code == 200
    assert retrieved.json["id"] == created["id"]
    assert retrieved.json["model"] == "gpt-4o-mini"
    assert retrieved.json["tools"] == []


@pytest.mark.parametrize("store", [True, False], ids=["store-true", "store-false"])
@pytest.mark.parametrize(
    ("cursor", "sequence_number"),
    [({}, 0), ({"starting_after": 1}, 2)],
    ids=["no-cursor", "after-in-progress"],
)
def test_background_stream_resumes_with_a_first_turn_function_call(
    client, monkeypatch, store, cursor, sequence_number
):
    monkeypatch.setattr(openai, "_STORED_RESPONSES", {})
    monkeypatch.setattr(openai, "_RESUMABLE_RESPONSES", set())
    body = {
        "model": "gpt-4o-mini",
        "input": "weather?",
        "tools": [{"type": "function", "name": "get_weather"}],
        "background": True,
        "stream": True,
        "store": store,
    }
    response = _post_deterministically(client, "/v1/responses", body)
    created, in_progress = [
        json.loads(_sse_value(block, "data")) for block in _sse_blocks(response)
    ]
    assert created["type"] == "response.created"
    assert in_progress["type"] == "response.in_progress"
    assert in_progress["sequence_number"] == 1

    response_id = created["response"]["id"]
    url = f"/v1/responses/{response_id}"
    query = {"stream": "true", **cursor}
    resumed = client.get(url, query_string=query)
    assert resumed.status_code == 200
    (completed,) = [
        json.loads(_sse_value(block, "data")) for block in _sse_blocks(resumed)
    ]
    assert completed["type"] == "response.completed"
    assert completed["sequence_number"] == sequence_number
    result = completed["response"]
    assert result["id"] == response_id
    assert result["status"] == "completed"
    assert result["tools"] == body["tools"]
    assert result["output"][0]["type"] == "function_call"
    assert result["output"][0]["name"] == "get_weather"
    assert result["usage"]["total_tokens"] > 0
    assert client.get(url).json == result
    assert client.get(url, query_string=query).data == resumed.data


@pytest.mark.parametrize("endpoint", ["/v1/responses", "/openai/v1/responses"])
@pytest.mark.parametrize(
    ("cursor", "sequence_number"),
    [({}, 0), ({"starting_after": 0}, 1), ({"starting_after": 1}, 2)],
    ids=["no-cursor", "after-created", "after-in-progress"],
)
def test_background_stream_resumes_with_an_incomplete_message(
    client, monkeypatch, endpoint, cursor, sequence_number
):
    monkeypatch.setattr(openai, "_STORED_RESPONSES", {})
    monkeypatch.setattr(openai, "_RESUMABLE_RESPONSES", set())
    response = _post_deterministically(client, endpoint, {
        "model": "gpt-4o-mini",
        "input": "[MOCK_INCOMPLETE] Tell me a long story",
        "background": True,
        "stream": True,
    })
    events = [
        json.loads(_sse_value(block, "data")) for block in _sse_blocks(response)
    ]
    assert [event["type"] for event in events] == [
        "response.created", "response.in_progress",
    ]
    assert [event["sequence_number"] for event in events] == [0, 1]
    response_id = events[0]["response"]["id"]
    for event in events:
        snapshot = event["response"]
        assert snapshot["id"] == response_id
        assert snapshot["status"] == "in_progress"
        assert snapshot["output"] == []
        assert snapshot["usage"] is None
        assert "incomplete_details" not in snapshot

    url = f"{endpoint}/{response_id}"
    query = {"stream": "true", **cursor}
    resumed = client.get(url, query_string=query)
    assert resumed.status_code == 200
    (terminal,) = [
        json.loads(_sse_value(block, "data")) for block in _sse_blocks(resumed)
    ]
    assert terminal["type"] == "response.incomplete"
    assert terminal["sequence_number"] == sequence_number
    result = terminal["response"]
    assert result["id"] == response_id
    assert result["status"] == "incomplete"
    assert result["incomplete_details"] == {"reason": "max_output_tokens"}
    (item,) = result["output"]
    assert item["type"] == "message"
    assert item["role"] == "assistant"
    assert item["status"] == "incomplete"
    assert item["content"] == [{
        "type": "output_text",
        "text": "This is a partial response from the mock server.",
        "annotations": [],
    }]
    assert client.get(url).json == result
    assert client.get(url, query_string=query).data == resumed.data


@pytest.mark.parametrize("store", [True, False], ids=["store-true", "store-false"])
def test_background_streams_preserve_tool_property_order(client, store):
    endpoint = "/v1/responses"
    parameters = {"type": "object"}
    body = {
        "model": "gpt-4o-mini",
        "input": [
            {"role": "user", "content": "weather?"},
            {
                "type": "function_call",
                "name": "get_weather",
                "call_id": "call_mock_001",
                "arguments": "{}",
            },
            {
                "type": "function_call_output",
                "call_id": "call_mock_001",
                "output": "70 degrees",
            },
        ],
        "tools": [
            {"type": "function", "name": "get_weather", "parameters": parameters}
        ],
        "store": store,
        "stream": True,
        "background": True,
    }

    replays = {}
    for property_names in (["location", "unit"], ["unit", "location"]):
        parameters["properties"] = {
            name: {"type": "string"} for name in property_names
        }
        # Flask's json= test client argument sorts keys.
        options = {"data": json.dumps(body), "content_type": "application/json"}
        response = client.post(endpoint, **options)
        assert response.status_code == 200
        assert response.mimetype == "text/event-stream"
        assert response.data == client.post(endpoint, **options).data

        created = json.loads(response.data.splitlines()[0].removeprefix(b"data: "))
        response_id = created["response"]["id"]
        assert response_id not in replays
        resumed = client.get(f"{endpoint}/{response_id}?stream=true&starting_after=1")
        assert resumed.status_code == 200
        completed = json.loads(resumed.data.splitlines()[0].removeprefix(b"data: "))
        assert completed["type"] == "response.completed"
        assert completed["sequence_number"] == 2
        properties = completed["response"]["tools"][0]["parameters"]["properties"]
        assert list(properties) == property_names
        assert client.get(f"{endpoint}/{response_id}").json == completed["response"]
        replays[response_id] = resumed.data

    for response_id, replay in replays.items():
        resumed = client.get(f"{endpoint}/{response_id}?stream=true&starting_after=1")
        assert resumed.status_code == 200
        assert resumed.data == replay


def test_anthropic_numbers_tool_calls_across_turns(client):
    first = client.post(
        "/v1/messages",
        json={
            "model": "claude-sonnet-4-20250514",
            "max_tokens": 1024,
            "messages": [{"role": "user", "content": "weather?"}],
            "tools": [{"name": "transfer_agent", "input_schema": {"type": "object"}}],
        },
    )
    handoff_call = first.json["content"][0]
    assert handoff_call["type"] == "tool_use"
    assert handoff_call["id"] == "toolu_mock_001"
    assert first.json["usage"]["service_tier"] == "standard"

    handoff = [
        {"role": "user", "content": "weather?"},
        {"role": "assistant", "content": [handoff_call]},
        {
            "role": "user",
            "content": [
                {
                    "type": "tool_result",
                    "tool_use_id": handoff_call["id"],
                    "content": "transferred",
                }
            ],
        },
    ]
    second = client.post(
        "/v1/messages",
        json={
            "model": "claude-sonnet-4-20250514",
            "max_tokens": 1024,
            "messages": handoff,
            "tools": [{"name": "get_weather", "input_schema": {"type": "object"}}],
        },
    )
    weather_call = second.json["content"][0]
    assert weather_call["id"] == "toolu_mock_002"
    assert weather_call["name"] == "get_weather"

    answered = handoff + [
        {"role": "assistant", "content": [weather_call]},
        {
            "role": "user",
            "content": [
                {
                    "type": "tool_result",
                    "tool_use_id": weather_call["id"],
                    "content": "70 degrees",
                }
            ],
        },
    ]
    third = client.post(
        "/v1/messages",
        json={
            "model": "claude-sonnet-4-20250514",
            "max_tokens": 1024,
            "messages": answered,
            "tools": [{"name": "get_weather", "input_schema": {"type": "object"}}],
        },
    )
    assert third.json["content"] == [{
        "type": "text", "text": "This is a response from the mock server.",
    }]
    assert third.json["stop_reason"] == "end_turn"


def test_anthropic_calls_the_same_tool_again_in_a_later_turn(client):
    response = client.post(
        "/v1/messages",
        json={
            "model": "claude-sonnet-4-20250514",
            "max_tokens": 1024,
            "messages": [
                {"role": "user", "content": "weather in Seattle?"},
                {
                    "role": "assistant",
                    "content": [
                        {
                            "type": "tool_use",
                            "id": "toolu_mock_001",
                            "name": "get_weather",
                            "input": {},
                        }
                    ],
                },
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": "toolu_mock_001",
                            "content": "70 degrees",
                        }
                    ],
                },
                {"role": "assistant", "content": "It is 70 degrees."},
                {"role": "user", "content": "and in Portland?"},
            ],
            "tools": [{"name": "get_weather", "input_schema": {"type": "object"}}],
        },
    )
    block = response.json["content"][0]
    assert block["type"] == "tool_use"
    assert block["name"] == "get_weather"
    assert block["id"] == "toolu_mock_002"
    assert response.json["usage"]["output_tokens_details"] == {"thinking_tokens": 4}


def test_anthropic_answers_when_a_tool_result_has_no_matching_call(client):
    """A result the mock cannot attribute to a call ends the exchange."""
    response = client.post(
        "/v1/messages",
        json={
            "model": "claude-sonnet-4-20250514",
            "max_tokens": 1024,
            "messages": [
                {"role": "user", "content": "weather in Seattle?"},
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": "toolu_x",
                            "content": "70 degrees",
                        }
                    ],
                },
            ],
            "tools": [{"name": "get_weather", "input_schema": {"type": "object"}}],
        },
    )
    assert response.json["content"] == [{
        "type": "text", "text": "This is a response from the mock server.",
    }]
    assert response.json["usage"]["output_tokens_details"] == {"thinking_tokens": 4}
    assert response.json["stop_reason"] == "end_turn"


def _sse_blocks(response):
    assert response.mimetype == "text/event-stream"
    text = response.get_data(as_text=True)
    *blocks, tail = text.replace("\r\n", "\n").replace("\r", "\n").split("\n\n")
    assert not tail, "SSE events must be delimited by a blank line"
    return blocks


def _sse_value(line, field):
    prefix = f"{field}:"
    assert line.startswith(prefix)
    return line.removeprefix(prefix).removeprefix(" ")


def _chat_sse_chunks(response):
    *blocks, terminal = _sse_blocks(response)
    assert _sse_value(terminal, "data") == "[DONE]"
    return [json.loads(_sse_value(block, "data")) for block in blocks]


def _chat_deltas(chunks, *, finish_reason, usage):
    assert chunks[-1]["usage"] == usage
    # OpenAI can report usage in a separate chunk with no choices.
    choice_chunks = chunks if chunks[-1]["choices"] else chunks[:-1]
    choices = []
    for chunk in choice_chunks:
        [choice] = chunk["choices"]
        assert choice["index"] == 0
        choices.append(choice)
    assert choices[0]["delta"]["role"] == "assistant"
    assert all(choice["finish_reason"] is None for choice in choices[:-1])
    assert choices[-1]["finish_reason"] == finish_reason
    return [choice["delta"] for choice in choices]


def _assert_chat_streamed_answer(response):
    deltas = _chat_deltas(
        _chat_sse_chunks(response),
        finish_reason="stop",
        usage={"prompt_tokens": 25, "completion_tokens": 6, "total_tokens": 31},
    )
    pieces = [delta.get("content") or "" for delta in deltas]
    assert join_fragmented_text(pieces) == "This is a mock streamed response."
    assert not any(delta.get("tool_calls") for delta in deltas)


def _named_sse_events(response):
    events = []
    for block in _sse_blocks(response):
        lines = block.split("\n")
        (name,) = (line for line in lines if line.startswith("event:"))
        data = "\n".join(
            _sse_value(line, "data") for line in lines if line.startswith("data:")
        )
        event = json.loads(data)
        assert _sse_value(name, "event") == event["type"]
        events.append(event)
    return events


def _ollama_chat_events(response):
    assert response.mimetype == "application/x-ndjson"
    *lines, tail = response.get_data(as_text=True).split("\n")
    assert not tail, "NDJSON records must end with a newline"
    events = [json.loads(line) for line in lines]
    assert events
    assert all(event["done"] is False for event in events[:-1])
    assert events[-1]["done"] is True
    return events


def test_anthropic_text_stream_events(client):
    model = "claude-sonnet-4-6"
    response = _post_deterministically(client, "/v1/messages", {
        "model": model, "max_tokens": 1024, "stream": True,
        "messages": [{"role": "user", "content": "hi"}],
    })
    start, block_start, *deltas, block_stop, end, stop = _named_sse_events(response)
    assert start["type"] == "message_start"
    message = start["message"]
    assert message["id"]
    assert message["type"] == "message"
    assert message["model"] == model
    assert message["role"] == "assistant"
    assert message["content"] == []
    assert message["stop_reason"] is None
    assert message["usage"] == {
        "input_tokens": 25,
        "output_tokens": 0,
        "service_tier": "standard",
    }
    assert block_start == {
        "type": "content_block_start", "index": 0,
        "content_block": {"type": "text", "text": ""},
    }
    for event in deltas:
        assert event["type"] == "content_block_delta"
        assert event["index"] == 0
        assert event["delta"]["type"] == "text_delta"
    pieces = [event["delta"]["text"] for event in deltas]
    assert join_fragmented_text(pieces) == "This is a mock streamed response."
    assert block_stop == {"type": "content_block_stop", "index": 0}
    assert end == {
        "type": "message_delta", "delta": {"stop_reason": "end_turn", "stop_sequence": None},
        "usage": {"output_tokens": 6, "output_tokens_details": {"thinking_tokens": 2}},
    }
    assert stop == {"type": "message_stop"}


def test_anthropic_message_reports_thinking_tokens_within_output_tokens(client):
    response = _post_deterministically(client, "/v1/messages", {
        "model": "claude-sonnet-4-20250514", "max_tokens": 1024,
        "messages": [{"role": "user", "content": "hi"}],
    })
    assert response.json["content"] == [{
        "type": "text", "text": "This is a response from the mock server.",
    }]
    usage = response.json["usage"]
    assert usage["output_tokens"] == 12
    assert usage["output_tokens_details"] == {"thinking_tokens": 4}


def test_anthropic_compaction_response(client):
    model = "claude-opus-4-6"
    response = _post_deterministically(
        client,
        "/v1/messages",
        {
            "model": model,
            "max_tokens": 1024,
            "messages": [{"role": "user", "content": "compact"}],
            "context_management": {
                "edits": [{"type": "compact_20260112", "pause_after_compaction": True}],
            },
        },
        headers={"anthropic-beta": "compact-2026-01-12"},
    )
    assert response.json["model"] == model
    assert response.json["stop_reason"] == "compaction"
    assert response.json["content"] == [{
        "type": "compaction", "encrypted_content": "opaque encrypted compaction state",
    }]
    assert response.json["usage"] == {
        "input_tokens": 25, "output_tokens": 8,
        "service_tier": "standard",
        "iterations": [{
            "type": "compaction", "input_tokens": 80, "output_tokens": 8,
            "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0,
        }],
    }


@pytest.mark.parametrize("stream", [False, True], ids=["sync", "stream"])
@pytest.mark.parametrize("requested", [None, "auto", "standard_only"])
def test_anthropic_reports_service_tier(client, stream, requested):
    body = {
        "model": "claude-sonnet-4-20250514",
        "max_tokens": 100,
        "messages": [{"role": "user", "content": "hi"}],
    }
    if requested is not None:
        body["service_tier"] = requested
    if stream:
        body["stream"] = True

    response = _post_deterministically(client, "/v1/messages", body)
    if stream:
        start = _named_sse_events(response)[0]
        assert start["message"]["usage"]["service_tier"] == "standard"
    else:
        assert response.json["usage"]["service_tier"] == "standard"


def test_chat_echoes_the_requested_model(client):
    response = client.post(
        "/v1/chat/completions",
        json={"model": "gpt-5", "messages": [{"role": "user", "content": "hi"}]},
    )
    body = response.json
    assert body["model"] == "gpt-5"
    assert body["choices"][0]["message"]["role"] == "assistant"
    assert body["usage"]["total_tokens"] > 0
    assert body["service_tier"] == "default"


def test_chat_returns_a_tool_call_when_tools_are_offered(client):
    response = client.post(
        "/v1/chat/completions",
        json={
            "model": "gpt-4o-mini",
            "messages": [{"role": "user", "content": "weather in Seattle?"}],
            "tools": [
                {
                    "type": "function",
                    "function": {
                        "name": "get_weather",
                        "parameters": {
                            "type": "object",
                            "properties": {"location": {"type": "string"}},
                        },
                    },
                }
            ],
        },
    )
    tool_calls = response.json["choices"][0]["message"]["tool_calls"]
    assert [call["function"]["name"] for call in tool_calls] == ["get_weather"]
    assert "location" in json.loads(tool_calls[0]["function"]["arguments"])


def test_bedrock_converse_returns_a_tool_use_when_tools_are_offered(client):
    body = {
        "messages": [
            {"role": "user", "content": [{"text": "weather in Seattle?"}]}
        ],
        "toolConfig": {
            "tools": [
                {
                    "toolSpec": {
                        "name": "get_current_weather",
                        "inputSchema": {
                            "json": {
                                "type": "object",
                                "properties": {"location": {"type": "string"}},
                                "required": ["location"],
                            }
                        },
                    }
                }
            ]
        },
    }
    path = "/model/anthropic.claude-3-5-sonnet-20240620-v1:0/converse"
    response = client.post(path, json=body)
    assert response.status_code == 200
    assert response.json["stopReason"] == "tool_use"
    message = response.json["output"]["message"]
    assert message["role"] == "assistant"
    (block,) = message["content"]
    tool_use = block["toolUse"]
    assert tool_use["toolUseId"]
    assert tool_use["name"] == "get_current_weather"
    assert tool_use["input"] == {"location": "Seattle"}

    # Once the result comes back the model answers instead of calling again.
    body["messages"].extend([
        message,
        {
            "role": "user",
            "content": [
                {
                    "toolResult": {
                        "toolUseId": tool_use["toolUseId"],
                        "content": [{"text": "70 degrees and sunny"}],
                    }
                }
            ],
        },
    ])
    answer = client.post(path, json=body)
    assert answer.status_code == 200
    assert answer.json["stopReason"] == "end_turn"
    assert answer.json["output"]["message"] == {
        "role": "assistant",
        "content": [{"text": "This is a response from the mock server."}],
    }


def test_bedrock_converse_calls_the_tool_the_request_chose(client):
    def tool(name):
        return {
            "toolSpec": {
                "name": name,
                "inputSchema": {"json": {"type": "object", "properties": {}}},
            }
        }

    body = {
        "messages": [{"role": "user", "content": [{"text": "hi"}]}],
        "toolConfig": {
            "tools": [tool("get_weather"), tool("get_time")],
            "toolChoice": {"tool": {"name": "get_time"}},
        },
    }
    response = client.post("/model/anthropic.claude-v2/converse", json=body)
    content = response.json["output"]["message"]["content"][0]
    assert content["toolUse"]["name"] == "get_time"


def test_bedrock_converse_answers_when_no_tool_is_offered(client):
    # Inventing a call would hand the client a tool it does not have.
    response = client.post(
        "/model/anthropic.claude-3-5-sonnet-20240620-v1:0/converse",
        json={"messages": [{"role": "user", "content": [{"text": "hi"}]}]},
    )
    assert response.status_code == 200
    assert response.json["stopReason"] == "end_turn"
    assert response.json["output"]["message"] == {
        "role": "assistant",
        "content": [{"text": "This is a response from the mock server."}],
    }


def test_bedrock_converse_stream_events(client):
    response = _post_deterministically(client, "/model/amazon.titan-text-express-v1/converse-stream", {
        "messages": [{"role": "user", "content": [{"text": "hi"}]}],
    })
    start, *deltas, block_stop, stop, metadata = aws_events(response)
    assert start == ("messageStart", {"role": "assistant"})
    assert all(
        name == "contentBlockDelta" and event["contentBlockIndex"] == 0
        for name, event in deltas
    )
    pieces = [event["delta"]["text"] for _, event in deltas]
    assert join_fragmented_text(pieces) == "This is a mock streamed response."
    assert block_stop == ("contentBlockStop", {"contentBlockIndex": 0})
    assert stop == ("messageStop", {"stopReason": "end_turn"})
    assert metadata == ("metadata", {
        "usage": {"inputTokens": 25, "outputTokens": 6, "totalTokens": 31},
        "metrics": {"latencyMs": 100},
    })


def test_bedrock_agent_creation_preserves_configuration_and_reports_status(client, monkeypatch):
    monkeypatch.setattr(bedrock_agent, "_AGENT_COUNTER", 0)
    body = {
        "agentName": "test-agent",
        "foundationModel": "anthropic.claude-3-haiku-20240307-v1:0",
        "instruction": "Report the weather using temperatures in Celsius.",
        "description": "A weather assistant for conformance tests.",
        "idleSessionTTLInSeconds": 1200,
        "agentResourceRoleArn": "arn:aws:iam::123456789012:role/WeatherAgentRole",
    }
    response = client.put("/agents/", json=body)
    assert response.status_code == 202
    agent = response.json["agent"]
    assert agent["agentId"]
    assert agent["agentArn"].endswith(f":agent/{agent['agentId']}")
    for key, value in body.items():
        assert agent[key] == value
    assert agent["agentStatus"] == "CREATING"
    assert agent["agentVersion"] == "DRAFT"

    second = client.put("/agents/", json=body)
    assert second.status_code == 202
    second_id = second.json["agent"]["agentId"]
    assert second_id
    assert second_id != agent["agentId"]


def _agent_orchestration_steps(foundation_model):
    text = "This is a response from the mock server."
    return [
        {"modelInvocationInput": {
            "traceId": "trace-mock-001",
            "type": "ORCHESTRATION",
            "foundationModel": foundation_model,
            "text": json.dumps({"messages": [{"role": "user", "content": "hi"}]}),
        }},
        {"modelInvocationOutput": {
            "traceId": "trace-mock-001",
            "rawResponse": {"content": text},
            "metadata": {"usage": {"inputTokens": 25, "outputTokens": 10}},
        }},
        {"observation": {
            "traceId": "trace-mock-001",
            "type": "FINISH",
            "finalResponse": {"text": text},
        }},
    ]


@pytest.mark.parametrize(
    "options",
    [
        pytest.param({}, id="default"),
        pytest.param({"enableTrace": False}, id="trace-disabled"),
        pytest.param({"enableTrace": True}, id="trace-enabled"),
        pytest.param({"streamingConfigurations": {"streamFinalResponse": False}}, id="stream-disabled"),
        pytest.param({"streamingConfigurations": {"streamFinalResponse": True}}, id="stream-enabled"),
    ],
)
def test_bedrock_agent_invocation_events(client, options):
    path = "/agents/AGENT00001/agentAliases/ALIAS00001/sessions/session-test/text"
    response = _post_deterministically(client, path, {"inputText": "hi", **options})
    assert response.headers["x-amzn-bedrock-agent-session-id"] == "session-test"
    assert response.headers["x-amz-bedrock-agent-content-type"] == "application/json"
    events = aws_events(response)
    assert all(name in {"chunk", "trace"} for name, _ in events)
    pieces = [
        base64.b64decode(event["bytes"]).decode("utf-8")
        for name, event in events
        if name == "chunk"
    ]
    if options.get("streamingConfigurations", {}).get("streamFinalResponse"):
        text = join_fragmented_text(pieces)
    else:
        (text,) = pieces
    assert text == "This is a response from the mock server."
    traces = [event for name, event in events if name == "trace"]
    if options.get("enableTrace"):
        assert traces == [
            {
                "agentId": "AGENT00001",
                "agentAliasId": "ALIAS00001",
                "agentVersion": "1",
                "sessionId": "session-test",
                "eventTime": "2026-04-08T00:00:00Z",
                "trace": {"orchestrationTrace": step},
            }
            for step in _agent_orchestration_steps("anthropic.claude-3-5-haiku-20241022-v1:0")
        ]
        assert [name for name, _ in events].index("chunk") == len(traces)
    else:
        assert traces == []


@pytest.mark.parametrize(
    "options",
    [
        pytest.param({}, id="default"),
        pytest.param({"enableTrace": False}, id="trace-disabled"),
        pytest.param({"enableTrace": True}, id="trace-enabled"),
        pytest.param({"streamingConfigurations": {"streamFinalResponse": False}}, id="stream-disabled"),
        pytest.param({"streamingConfigurations": {"streamFinalResponse": True}}, id="stream-enabled"),
    ],
)
def test_bedrock_inline_agent_invocation_events(client, options):
    body = {
        "foundationModel": "arn:aws:bedrock:us-east-1::foundation-model/anthropic.claude-3-5-haiku-20241022-v1:0",
        "instruction": "You are a helpful inline assistant that answers questions clearly.",
        "inputText": "hi",
        **options,
    }
    response = _post_deterministically(client, "/agents/inline-session-test", body)
    assert response.headers["x-amz-bedrock-agent-session-id"] == "inline-session-test"
    assert response.headers["x-amzn-bedrock-agent-content-type"] == "application/json"
    events = aws_events(response)
    assert all(name in {"chunk", "trace"} for name, _ in events)
    pieces = [
        base64.b64decode(event["bytes"]).decode("utf-8")
        for name, event in events
        if name == "chunk"
    ]
    if options.get("streamingConfigurations", {}).get("streamFinalResponse"):
        text = join_fragmented_text(pieces)
    else:
        (text,) = pieces
    assert text == "This is a response from the mock server."
    traces = [event for name, event in events if name == "trace"]
    if options.get("enableTrace"):
        assert traces == [
            {
                "sessionId": "inline-session-test",
                "eventTime": "2026-04-08T00:00:00Z",
                "trace": {"orchestrationTrace": step},
            }
            for step in _agent_orchestration_steps(body["foundationModel"])
        ]
        assert [name for name, _ in events].index("chunk") == len(traces)
    else:
        assert traces == []


def _event_stream_chunks(response):
    """Decode the model payloads out of a Bedrock binary event stream."""
    chunks = []
    for event_type, frame in aws_events(response):
        assert event_type == "chunk"
        chunks.append(json.loads(base64.b64decode(frame["bytes"]).decode("utf-8")))
    return chunks


def test_bedrock_invoke_reports_tokens_in_headers(client):
    response = client.post(
        "/model/amazon.titan-text-express-v1/invoke", json={"inputText": "hi"}
    )
    assert response.headers["x-amzn-bedrock-input-token-count"] == "5"
    assert response.headers["x-amzn-bedrock-output-token-count"] == "10"
    # The SDK reads the modeled `contentType` off this header, not Content-Type.
    assert response.headers["x-amzn-bedrock-content-type"] == "application/json"
    assert response.json["results"][0]["completionReason"] == "FINISH"


def test_bedrock_invoke_answers_in_the_model_family_shape(client):
    """InvokeModel passes the model's own body through, so each family has its own shape."""
    titan = client.post(
        "/model/amazon.titan-text-express-v1/invoke", json={"inputText": "hi"}
    ).json
    claude = client.post(
        "/model/anthropic.claude-3-5-sonnet-20240620-v1:0/invoke",
        json={
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 32,
            "messages": [{"role": "user", "content": "hi"}],
        },
    ).json
    llama = client.post(
        "/model/meta.llama3-8b-instruct-v1:0/invoke",
        json={"prompt": "hi", "max_gen_len": 32},
    ).json
    assert titan["results"][0]["outputText"]
    assert claude["content"][0]["text"]
    assert claude["usage"]["output_tokens"] == 10
    assert llama["generation"]
    assert llama["prompt_token_count"] == 5
    assert llama["generation_token_count"] == 10
    assert llama["stop_reason"] == "stop"


@pytest.mark.parametrize(
    ("model_id", "body", "expected_dimensions", "expected_types"),
    [
        pytest.param("amazon.titan-embed-text-v1", {"inputText": "hi"}, 1536, None, id="v1"),
        pytest.param(
            "amazon.titan-embed-text-v2:0", {"inputText": "hi"}, 1024, ["float"], id="v2-default"
        ),
        pytest.param(
            "amazon.titan-embed-text-v2:0",
            {"inputText": "hi", "dimensions": 512, "embeddingTypes": ["float"]},
            512,
            ["float"],
            id="explicit-dimensions-and-types",
        ),
    ],
)
def test_bedrock_invoke_embeddings_return_a_vector_and_input_tokens(
    client, model_id, body, expected_dimensions, expected_types
):
    response = client.post(f"/model/{model_id}/invoke", json=body)
    assert response.status_code == 200
    assert response.headers["x-amzn-bedrock-input-token-count"] == "8"
    payload = response.json
    assert payload["inputTextTokenCount"] == 8
    embedding = payload["embedding"]
    assert isinstance(embedding, list)
    assert len(embedding) == expected_dimensions
    assert all(type(value) in (int, float) for value in embedding)
    if expected_types is None:
        assert "embeddingsByType" not in payload
    else:
        assert set(payload["embeddingsByType"]) == set(expected_types)
        assert len(payload["embeddingsByType"]["float"]) == expected_dimensions


def test_bedrock_invoke_titan_v2_binary_only_omits_float_embedding(client):
    response = client.post(
        "/model/amazon.titan-embed-text-v2:0/invoke",
        json={"inputText": "hi", "embeddingTypes": ["binary"]},
    )
    assert response.status_code == 200
    payload = response.json
    assert "embedding" not in payload
    assert set(payload["embeddingsByType"]) == {"binary"}
    assert len(payload["embeddingsByType"]["binary"]) == 1024


def test_bedrock_invoke_parses_json_body_without_json_content_type(client):
    response = client.post(
        "/model/amazon.titan-embed-text-v2:0/invoke",
        data=json.dumps({"inputText": "hi", "dimensions": 512}),
        content_type="application/octet-stream",
    )
    assert response.status_code == 200
    assert len(response.json["embedding"]) == 512


def test_bedrock_invoke_stream_frames_titan_chunks(client):
    response = client.post(
        "/model/amazon.titan-text-express-v1/invoke-with-response-stream",
        json={"inputText": "hi"},
    )
    assert response.status_code == 200
    assert response.headers["x-amzn-bedrock-content-type"] == "application/json"

    chunks = _event_stream_chunks(response)
    *deltas, end = chunks
    pieces = [chunk["outputText"] for chunk in chunks]
    assert join_fragmented_text(pieces) == "This is a test"
    # Titan only fills the running token count on the last chunk.
    assert all(chunk["totalOutputTextTokenCount"] is None for chunk in deltas)
    assert end["totalOutputTextTokenCount"] == 10
    assert end["completionReason"] == "FINISH"
    assert end["amazon-bedrock-invocationMetrics"]["outputTokenCount"] == 10


def test_bedrock_invoke_stream_frames_anthropic_events(client):
    model_id = "anthropic.claude-3-5-sonnet-20240620-v1:0"
    response = client.post(
        f"/model/{model_id}/invoke-with-response-stream",
        json={
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 32,
            "messages": [{"role": "user", "content": "hi"}],
        },
    )
    assert response.status_code == 200
    assert response.headers["x-amzn-bedrock-content-type"] == "application/json"
    start, block_start, *deltas, block_stop, end, stop = _event_stream_chunks(response)
    assert start["type"] == "message_start"
    assert start["message"]["model"] == model_id
    assert block_start["type"] == "content_block_start"
    assert all(chunk["type"] == "content_block_delta" for chunk in deltas)
    pieces = [chunk["delta"]["text"] for chunk in deltas]
    assert join_fragmented_text(pieces) == "This is a test"
    assert block_stop["type"] == "content_block_stop"
    assert end["type"] == "message_delta"
    assert end["delta"]["stop_reason"] == "end_turn"
    assert end["usage"]["output_tokens"] == 10
    assert stop["type"] == "message_stop"


def test_bedrock_invoke_stream_frames_llama_chunks(client):
    response = client.post(
        "/model/meta.llama3-8b-instruct-v1:0/invoke-with-response-stream",
        json={"prompt": "hi", "max_gen_len": 32},
    )
    assert response.status_code == 200
    assert response.headers["x-amzn-bedrock-content-type"] == "application/json"

    chunks = _event_stream_chunks(response)
    *deltas, end = chunks
    pieces = [chunk["generation"] for chunk in chunks]
    assert join_fragmented_text(pieces) == "This is a test"
    assert all(chunk["stop_reason"] is None for chunk in deltas)
    assert end["generation_token_count"] == 10
    assert end["stop_reason"] == "stop"
    assert end["amazon-bedrock-invocationMetrics"]["outputTokenCount"] == 10


def test_embeddings_treat_token_ids_as_one_input(client):
    response = client.post(
        "/v1/embeddings",
        json={"model": "text-embedding-3-small", "input": [1, 2, 3, 4, 5]},
    )
    assert len(response.json["data"]) == 1


def test_embeddings_reject_an_empty_input(client):
    response = client.post(
        "/v1/embeddings", json={"model": "text-embedding-3-small", "input": []}
    )
    assert response.status_code == 400


def test_embeddings_survive_an_unusable_dimension_count(client):
    response = client.post(
        "/v1/embeddings",
        json={
            "model": "text-embedding-3-small",
            "input": "hi",
            "dimensions": "not-a-number",
        },
    )
    assert response.status_code == 200
    assert len(response.json["data"][0]["embedding"]) == 256


@pytest.mark.parametrize("stream", [False, True], ids=["json", "sse"])
@pytest.mark.parametrize(
    "requested,expected",
    [
        (None, "default"),
        ("auto", "default"),  # "auto" asks the API to choose a tier.
        ("flex", "flex"),
        ("priority", "priority"),
    ],
)
def test_chat_reports_the_service_tier_that_served_the_request(
    client, stream, requested, expected
):
    body = {"model": "gpt-4o-mini", "messages": [{"role": "user", "content": "hi"}]}
    if requested is not None:
        body["service_tier"] = requested
    if stream:
        body["stream"] = True

    response = client.post("/v1/chat/completions", json=body)
    result = _chat_sse_chunks(response)[0] if stream else response.json
    assert result["service_tier"] == expected


@pytest.mark.parametrize(
    ("string_format", "parse", "expected"),
    [
        ("date", date.fromisoformat, date(2023, 11, 14)),
        ("time", time.fromisoformat, time(22, 13, 20)),
        ("uuid", UUID, UUID("00000000-0000-4000-8000-000000000000")),
        ("email", parseaddr, ("", "mock@example.com")),
        ("uri", urlparse, urlparse("https://example.com/mock")),
    ],
    ids=["date", "time", "uuid", "email", "uri"],
)
def test_json_schema_string_formats_are_parseable(client, string_format, parse, expected):
    response = _post_deterministically(client, "/v1/chat/completions", {
        "model": "gpt-4o-mini",
        "messages": [{"role": "user", "content": "return a formatted value"}],
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": "formatted_value",
                # The strict subset does not support the uri format.
                "schema": {
                    "type": "object",
                    "properties": {"value": {"type": "string", "format": string_format}},
                    "required": ["value"],
                    "additionalProperties": False,
                },
            },
        },
    })
    value = json.loads(response.json["choices"][0]["message"]["content"])["value"]
    assert isinstance(value, str)
    assert parse(value) == expected


def test_json_schema_follows_refs_and_skips_null_branches(client):
    # The shape a schema generated from a class has.
    response = client.post(
        "/v1/chat/completions",
        json={
            "model": "gpt-4o-mini",
            "messages": [{"role": "user", "content": "hi"}],
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "forecast",
                    "schema": {
                        "type": "object",
                        "$defs": {
                            "Day": {
                                "type": "object",
                                "properties": {"summary": {"type": "string"}},
                            }
                        },
                        "properties": {
                            "days": {
                                "type": "array",
                                "items": {"$ref": "#/$defs/Day"},
                            },
                            "note": {
                                "anyOf": [
                                    {"type": "null"},
                                    {"type": "string"},
                                ]
                            },
                            "issued": {"type": "string", "format": "date-time"},
                        },
                    },
                },
            },
        },
    )
    answer = json.loads(response.json["choices"][0]["message"]["content"])
    assert answer == {
        "days": [{"summary": "mock-summary"}],
        "note": "mock-note",
        "issued": "2023-11-14T22:13:20Z",
    }


@pytest.mark.parametrize(
    ("schema", "expected"),
    [
        (
            {"oneOf": [{"type": "null"}, {"type": "integer"}, {"type": "string"}]},
            1,
        ),
        (
            {
                "properties": {"label": {"type": "string"}},
                "allOf": [
                    {"type": "object", "properties": {"count": {"type": "integer"}}},
                    {"properties": {"enabled": {"type": "boolean"}}},
                ],
            },
            {"label": "mock-label", "count": 1, "enabled": True},
        ),
        ({"type": "boolean", "const": False}, False),
        ({"type": ["null", "integer"]}, 1),
    ],
    ids=["one-of", "all-of", "const", "nullable-type-list"],
)
def test_json_schema_composition_and_literal_values(client, schema, expected):
    response = _post_deterministically(client, "/v1/chat/completions", {
        "model": "gpt-4o-mini",
        "messages": [{"role": "user", "content": "hi"}],
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": "result",
                "schema": {"type": "object", "properties": {"result": schema}},
            },
        },
    })
    answer = json.loads(response.json["choices"][0]["message"]["content"])
    assert answer == {"result": expected}
    assert type(answer["result"]) is type(expected)


def test_json_schema_cuts_off_a_self_referencing_model(client):
    response = client.post(
        "/v1/chat/completions",
        json={
            "model": "gpt-4o-mini",
            "messages": [{"role": "user", "content": "hi"}],
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "node",
                    "schema": {
                        "type": "object",
                        "$defs": {
                            "Node": {
                                "type": "object",
                                "properties": {"child": {"$ref": "#/$defs/Node"}},
                            }
                        },
                        "properties": {"root": {"$ref": "#/$defs/Node"}},
                    },
                },
            },
        },
    )
    assert response.status_code == 200
    answer = json.loads(response.json["choices"][0]["message"]["content"])
    assert isinstance(answer, dict)
    assert set(answer) == {"root"}
    node = answer["root"]
    for depth in range(100):
        assert isinstance(node, dict)
        if not node:
            assert depth >= 2, "Expected the schema's child reference to repeat"
            break
        assert set(node) == {"child"}
        node = node["child"]
    else:
        pytest.fail("Self-referencing output must terminate within 100 nodes")


@pytest.mark.parametrize(
    ("config_key", "schema_key", "mime_key"),
    [
        ("generationConfig", "responseSchema", "responseMimeType"),
        ("generation_config", "responseSchema", "responseMimeType"),
        ("generationConfig", "response_schema", "responseMimeType"),
        ("generationConfig", "responseSchema", "response_mime_type"),
    ],
)
def test_google_answers_a_response_schema_with_matching_json(
    client, config_key, schema_key, mime_key
):
    response = client.post(
        "/v1beta/models/gemini-2.0-flash:generateContent",
        json={
            "contents": [{"role": "user", "parts": [{"text": "weather?"}]}],
            config_key: {
                mime_key: "application/json",
                # Gemini spells its schema in upper-case enum names.
                schema_key: {
                    "type": "OBJECT",
                    "properties": {
                        "location": {"type": "STRING"},
                        "temperature": {"type": "INTEGER"},
                    },
                },
            },
        },
    )
    assert response.status_code == 200
    text = response.json["candidates"][0]["content"]["parts"][0]["text"]
    assert json.loads(text) == {"location": "Seattle", "temperature": 1}


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        (
            "post",
            "/models/gemini-2.0-flash:generateContent",
            {"contents": [{"role": "user", "parts": [{"text": "hi"}]}]},
        ),
        (
            "post",
            "/models/gemini-2.0-flash:streamGenerateContent?alt=sse",
            {"contents": [{"role": "user", "parts": [{"text": "hi"}]}]},
        ),
        (
            "post",
            f"/{GEMINI_EMBEDDING_MODEL}:batchEmbedContents",
            {
                "requests": [
                    {
                        "model": GEMINI_EMBEDDING_MODEL,
                        "content": {"parts": [{"text": "one"}]},
                    },
                ],
            },
        ),
        ("post", "/interactions", {"model": "gemini-2.5-flash", "input": "hi"}),
        ("get", "/interactions/interaction-fetch-1?stream=false", None),
    ],
)
def test_google_v1_answers_like_v1beta(client, method, path, body):
    """google-genai 2 calls v1beta and google-genai 3 calls v1; both get one answer."""
    v1beta = getattr(client, method)(f"/v1beta{path}", json=body)
    v1 = getattr(client, method)(f"/v1{path}", json=body)
    assert v1.status_code == v1beta.status_code == 200
    assert v1.mimetype == v1beta.mimetype
    assert v1.get_data() == v1beta.get_data()


def test_v1_agents_stays_anthropic(client):
    """Gemini agents stay on v1beta: Anthropic already answers POST /v1/agents."""
    response = client.post("/v1/agents", json={"model": "claude-sonnet-4-20250514"})
    assert response.status_code == 200
    assert response.json["type"] == "agent"
    assert response.json["model"] == {"id": "claude-sonnet-4-20250514"}


@pytest.mark.parametrize("body,expected", [
    ({}, {"name": "agents/mock-agent-123", "displayName": "test-agent"}),
    ({"name": "custom-agent", "display_name": "Custom"},
     {"name": "agents/custom-agent", "displayName": "Custom"}),
])
def test_google_agent_creation(client, body, expected):
    assert _post_deterministically(client, "/v1beta/agents", body).json == expected


def test_google_batch_embeddings_answer_one_vector_per_request(client):
    response = client.post(
        f"/v1beta/{GEMINI_EMBEDDING_MODEL}:batchEmbedContents",
        json={
            "requests": [
                {
                    "model": GEMINI_EMBEDDING_MODEL,
                    "content": {"parts": [{"text": "one"}]},
                },
                {
                    "model": GEMINI_EMBEDDING_MODEL,
                    "content": {"parts": [{"text": "two"}]},
                },
            ]
        },
    )
    assert len(response.json["embeddings"]) == 2
    assert response.json["usageMetadata"]["promptTokenCount"] == 16


def test_google_single_embedding_response(client):
    response = _post_deterministically(client, "/v1beta/models/text-embedding-004:embedContent", {
        "content": {"parts": [{"text": "hi"}]},
    })
    assert response.json == {
        "embedding": {"values": [0.001] * 256},
        "usageMetadata": {"promptTokenCount": 8},
    }


@pytest.mark.parametrize("instances", [[], [{"content": "hi"}], [{"content": "hi"}, {"content": "there"}]])
def test_vertex_predict_embeddings(client, instances):
    response = _post_deterministically(client,
        "/v1/projects/test/locations/us-central1/publishers/google/models/text-embedding-004:predict",
        {"instances": instances},
    )
    assert response.json == {
        "predictions": [{"embeddings": {"values": [0.001] * 256}} for _ in instances],
        "metadata": {"billableCharacterCount": 13},
    }


def test_embeddings_answer_one_vector_per_input(client):
    response = client.post(
        "/v1/embeddings",
        json={
            "model": "text-embedding-3-small",
            "input": ["one", "two", "three"],
            "dimensions": 8,
        },
    )
    data = response.json["data"]
    assert [entry["index"] for entry in data] == [0, 1, 2]
    assert all(len(entry["embedding"]) == 8 for entry in data)
    assert response.json["usage"]["prompt_tokens"] == 24


def test_chat_answers_a_json_schema_with_a_matching_object(client):
    response = client.post(
        "/v1/chat/completions",
        json={
            "model": "gpt-4o-mini",
            "messages": [{"role": "user", "content": "how is the weather?"}],
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "forecast",
                    "strict": True,
                    "schema": {
                        "type": "object",
                        "additionalProperties": False,
                        "properties": {
                            "location": {"type": "string"},
                            "temperature": {"type": "integer"},
                            "conditions": {"type": "string", "enum": ["sunny", "rainy"]},
                            "days": {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "properties": {"summary": {"type": "string"}},
                                    "additionalProperties": False,
                                    "required": ["summary"],
                                },
                            },
                        },
                        "required": ["location", "temperature", "conditions", "days"],
                    },
                },
            },
        },
    )
    answer = json.loads(response.json["choices"][0]["message"]["content"])
    assert answer == {
        "location": "Seattle",
        "temperature": 1,
        "conditions": "sunny",
        "days": [{"summary": "mock-summary"}],
    }


@pytest.mark.parametrize("prompt,count", [
    ("Format your final answer according to the following OpenAPI schema", 1),
    ("Task Execution Planner", 1),
    ("Task Execution Planner: Task Number 1 - first; Task Number 2 - second", 2),
])
def test_openai_planner_responses(client, prompt, count):
    response = _post_deterministically(client, "/v1/chat/completions", {
        "model": "test-model", "messages": [{"role": "system", "content": prompt}],
    })
    assert response.json["model"] == "test-model"
    assert response.json["choices"][0]["finish_reason"] == "stop"
    plans = json.loads(response.json["choices"][0]["message"]["content"])
    assert plans == {"list_of_plans_per_task": [
        {
            "task_number": index, "task": f"task {index}",
            "plan": f"Step 1: Identify the inputs required for task {index}. Step 2: Run the appropriate tool. Step 3: Summarize the result.",
        }
        for index in range(1, count + 1)
    ]}


def test_openai_end_of_plan_response(client):
    response = _post_deterministically(client, "/v1/chat/completions", {
        "model": "gpt-4o-mini",
        "messages": [{"role": "system", "content": "End the plan with <END_OF_PLAN>"}],
    })
    assert response.json["choices"][0]["message"]["content"] == (
        "Plan:\n1. Identify the inputs required to answer the question.\n"
        "2. Look up the relevant facts.\n"
        "3. Given the above steps taken, please respond to the users original question.\n"
        "<END_OF_PLAN>"
    )


@pytest.mark.parametrize("prompt,explanation", [
    ("Relevance-Judge", "The response directly answers the user's question and stays fully on topic."),
    ("Relevance Evaluator", "The response directly answers the user's question and stays fully on topic."),
    ("Evaluate this answer", "The response satisfies the evaluator request."),
])
def test_openai_json_object_evaluator_response(client, prompt, explanation):
    response = _post_deterministically(client, "/v1/chat/completions", {
        "model": "gpt-4o-mini",
        "messages": [{"role": "system", "content": f"{prompt}\nReturn a JSON object."}],
        "response_format": {"type": "json_object"},
    })
    assert json.loads(response.json["choices"][0]["message"]["content"]) == {
        "explanation": explanation, "score": 5,
    }


def test_openai_planner_retry_responses(client):
    model = "gpt-4.1-mini"
    body = {
        "model": model,
        "messages": [{"role": "system", "content": "Task Execution Planner [FORCE_PLANNER_MULTI_CALL]"}],
    }
    refused = _post_deterministically(client, "/v1/chat/completions", {
        **body,
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "plan", "schema": {"type": "object"}},
        },
    }).json
    assert refused["model"] == model
    assert refused["choices"][0]["finish_reason"] == "stop"
    assert refused["choices"][0]["message"]["refusal"] == "I am unable to produce structured output for that request."
    assert refused["choices"][0]["message"]["content"] is None
    invalid = _post_deterministically(client, "/v1/chat/completions", body).json
    assert invalid["model"] == model
    assert invalid["choices"][0]["message"]["content"] == "I drafted this plan but it is not in the requested schema."
    with pytest.raises(json.JSONDecodeError):
        json.loads(invalid["choices"][0]["message"]["content"])
    converted = _post_deterministically(client, "/v1/chat/completions", {
        **body,
        "messages": [{
            "role": "system",
            "content": "Format your final answer according to the following OpenAPI schema",
        }],
    }).json
    plans = json.loads(converted["choices"][0]["message"]["content"])
    assert plans["list_of_plans_per_task"][0]["task_number"] == 1


def test_chat_streams_when_asked(client):
    response = client.post(
        "/v1/chat/completions",
        json={
            "model": "gpt-4o-mini",
            "messages": [{"role": "user", "content": "hi"}],
            "stream": True,
            "stream_options": {"include_usage": True},
        },
    )
    _assert_chat_streamed_answer(response)


def test_streaming_chat_calls_an_offered_tool(client):
    """A framework that only streams still has to see the tool exchange."""
    tool = {
        "type": "function",
        "function": {
            "name": "get_current_weather",
            "parameters": {
                "type": "object",
                "properties": {"location": {"type": "string"}},
            },
        },
    }
    response = client.post(
        "/v1/chat/completions",
        json={
            "model": "gpt-4o-mini",
            "messages": [{"role": "user", "content": "weather in Seattle?"}],
            "tools": [tool],
            "stream": True,
            "stream_options": {"include_usage": True},
        },
    )
    deltas = _chat_deltas(
        _chat_sse_chunks(response),
        finish_reason="tool_calls",
        usage={"prompt_tokens": 50, "completion_tokens": 20, "total_tokens": 70},
    )
    calls = streamed_tool_calls(
        (delta.get("tool_calls") or [] for delta in deltas),
        require_argument_continuation=True,
    )
    assert set(calls) == {0}
    assert calls[0]["id"] == "call_mock_001"
    assert calls[0]["type"] == "function"
    assert calls[0]["function"]["name"] == "get_current_weather"
    assert json.loads(calls[0]["function"]["arguments"]) == {"location": "Seattle"}


def test_streaming_chat_answers_once_the_tool_has_replied(client):
    """The second round trip is an answer, not the same call again."""
    response = client.post(
        "/v1/chat/completions",
        json={
            "model": "gpt-4o-mini",
            "messages": [
                {"role": "user", "content": "weather in Seattle?"},
                {
                    "role": "assistant",
                    "tool_calls": [{
                        "id": "call_mock_001",
                        "type": "function",
                        "function": {
                            "name": "get_current_weather",
                            "arguments": '{"location": "Seattle"}',
                        },
                    }],
                },
                {"role": "tool", "content": "70 degrees", "tool_call_id": "call_mock_001"},
            ],
            "tools": [_openai_tool("get_current_weather")],
            "stream": True,
            "stream_options": {"include_usage": True},
        },
    )
    _assert_chat_streamed_answer(response)


def test_mistral_chat_calls_an_offered_tool(client):
    """The id has to be nine alphanumerics or Mistral rejects it coming back."""
    response = client.post(
        "/mistral/v1/chat/completions",
        json={
            "model": "mistral-medium-latest",
            "messages": [{"role": "user", "content": "weather in Seattle?"}],
            "tools": [
                {
                    "type": "function",
                    "function": {
                        "name": "get_current_weather",
                        "parameters": {
                            "type": "object",
                            "properties": {"location": {"type": "string"}},
                        },
                    },
                }
            ],
        },
    )
    call = response.json["choices"][0]["message"]["tool_calls"][0]
    assert re.fullmatch(r"[A-Za-z0-9]{9}", call["id"])
    assert call["function"]["name"] == "get_current_weather"
    assert json.loads(call["function"]["arguments"]) == {"location": "Seattle"}
    assert response.json["choices"][0]["finish_reason"] == "tool_calls"
    assert response.json["model"] == "mistral-medium-latest"


def test_mistral_chat_answers_once_the_tool_has_replied(client):
    response = client.post(
        "/mistral/v1/chat/completions",
        json={
            "model": "mistral-small-latest",
            "messages": [
                {"role": "user", "content": "weather in Seattle?"},
                {
                    "role": "tool",
                    "name": "get_current_weather",
                    "content": "70 degrees",
                    "tool_call_id": "callmock1",
                },
            ],
            "tools": [{"type": "function", "function": {"name": "get_current_weather"}}],
        },
    )
    assert response.json["choices"][0]["message"]["tool_calls"] is None
    assert response.json["choices"][0]["finish_reason"] == "stop"


def test_mistral_chat_meters_audio_input_in_seconds(client):
    """Mistral has no audio token count: the usage figure is a duration."""
    response = client.post(
        "/mistral/v1/chat/completions",
        json={
            "model": "voxtral-mini-latest",
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "what do you hear?"},
                        {"type": "input_audio", "input_audio": WAV_AUDIO},
                    ],
                }
            ],
        },
    )
    assert response.json["usage"]["prompt_audio_seconds"] > 0


def test_mistral_chat_streams_the_same_answer_it_would_return(client):
    """Streamed and non-streamed are one response, so they cannot drift."""
    body = {
        "model": "mistral-small-latest",
        "messages": [{"role": "user", "content": "hi"}],
    }
    complete = client.post("/mistral/v1/chat/completions", json=body)
    streamed = client.post("/mistral/v1/chat/completions", json={**body, "stream": True})
    [choice] = complete.json["choices"]
    deltas = _chat_deltas(
        _chat_sse_chunks(streamed),
        finish_reason=choice["finish_reason"],
        usage=complete.json["usage"],
    )
    text = join_fragmented_text([delta.get("content") or "" for delta in deltas])
    assert text.strip() == choice["message"]["content"]


def test_mistral_tool_call_stream_matches_non_streaming_response(client):
    path = "/mistral/v1/chat/completions"
    model = "mistral-small-latest"
    body = {
        "model": model, "messages": [{"role": "user", "content": "weather?"}],
        "tools": [{"type": "function", "function": {
            "name": "get_weather", "parameters": {
                "type": "object", "properties": {"location": {"type": "string"}},
                "required": ["location"],
            },
        }}],
    }
    complete = _post_deterministically(client, path, {**body, "stream": False}).json
    streamed = _post_deterministically(client, path, {**body, "stream": True})
    events = _chat_sse_chunks(streamed)
    assert all(event["model"] == model for event in events)
    deltas = _chat_deltas(
        events,
        finish_reason="tool_calls",
        usage={"prompt_tokens": 50, "completion_tokens": 20, "total_tokens": 70},
    )
    message = complete["choices"][0]["message"]
    content = "".join(delta.get("content") or "" for delta in deltas)
    assert content == message["content"]
    calls = streamed_tool_calls(delta.get("tool_calls") or [] for delta in deltas)
    indexed_calls = [{"index": index, **call} for index, call in calls.items()]
    assert indexed_calls == message["tool_calls"]
    assert calls[0]["id"] == "callmock1"
    assert calls[0]["function"]["name"] == "get_weather"
    assert json.loads(calls[0]["function"]["arguments"]) == {"location": "Seattle"}


@pytest.mark.parametrize("stream", [False, True], ids=["non-streaming", "streaming"])
def test_mistral_answers_a_json_schema_request_with_that_schema(client, stream):
    response = _post_deterministically(
        client,
        "/mistral/v1/chat/completions",
        {
            "model": "mistral-small-latest",
            "messages": [{"role": "user", "content": "weather in Portland?"}],
            "stream": stream,
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "forecast", "schema": PORTLAND_FORECAST_SCHEMA},
            },
        },
    )
    if stream:
        deltas = _chat_deltas(
            _chat_sse_chunks(response),
            finish_reason="stop",
            usage={"prompt_tokens": 25, "completion_tokens": 12, "total_tokens": 37},
        )
        content = join_fragmented_text([delta.get("content") or "" for delta in deltas])
    else:
        content = response.json["choices"][0]["message"]["content"]
    assert json.loads(content) == {"location": "Portland", "temperature": 17}


@pytest.mark.parametrize("model", [None, "test-codestral"], ids=["default-model", "requested-model"])
def test_mistral_fim_returns_a_completion_with_the_requested_model(client, model):
    body = {"prompt": "def add(a, b):", "suffix": "\n"}
    if model is not None:
        body["model"] = model
    response = _post_deterministically(client, "/mistral/v1/fim/completions", body)
    assert response.json["id"] == "mistral-mock-fim-001"
    assert response.json["object"] == "chat.completion"
    assert response.json["model"] == (model or "codestral-latest")
    assert response.json["choices"] == [{
        "index": 0,
        "message": {
            "role": "assistant", "content": "    return a + b\n", "tool_calls": None,
        },
        "finish_reason": "stop",
    }]
    assert response.json["usage"] == {
        "prompt_tokens": 25, "completion_tokens": 12, "total_tokens": 37,
    }


def test_mistral_embedding_usage_scales_with_input_count_not_dimension(client):
    def embed(inputs, *, dimension, expected_indices):
        response = client.post(
            "/mistral/v1/embeddings",
            json={
                "model": "codestral-embed",
                "input": inputs,
                "output_dimension": dimension,
            },
        )
        assert response.status_code == 200
        result = response.json
        assert [entry["index"] for entry in result["data"]] == expected_indices
        assert all(len(entry["embedding"]) == dimension for entry in result["data"])
        usage = result["usage"]
        assert usage["prompt_tokens"] > 0
        assert usage["total_tokens"] == usage["prompt_tokens"]
        return usage["prompt_tokens"]

    single_tokens = embed("one", dimension=512, expected_indices=[0])
    batch = ["one"] * 3
    batch_tokens = embed(batch, dimension=512, expected_indices=[0, 1, 2])
    assert batch_tokens == len(batch) * single_tokens
    assert embed(batch, dimension=1024, expected_indices=[0, 1, 2]) == batch_tokens


# Azure routes the same operation under a deployment path; instrumentations
# read the URL, so the alias has to serve the identical body.
def test_azure_deployment_path_matches_the_plain_one(client):
    body = {"model": "gpt-4o-mini", "messages": [{"role": "user", "content": "hi"}]}
    plain = client.post("/v1/chat/completions", json=body)
    deployment = client.post(
        "/openai/deployments/gpt-4o-mini/chat/completions", json=body
    )
    assert deployment.get_data() == plain.get_data()


# ─── Behaviours a scenario elsewhere depends on ─────────────────────────────


def test_azure_agent_version_creation_and_deletion(client):
    body = {
        "definition": {"kind": "prompt", "model": "test-model"},
        "description": "test description",
        "metadata": {"purpose": "test"},
    }
    response = _post_deterministically(client, "/agents/test-agent/versions", body)
    assert response.json == {
        "object": "agent.version",
        "id": "agent-version-mock-001",
        "name": "test-agent",
        "version": "1",
        "created_at": "2026-04-08T00:00:00Z",
        **body,
    }
    deleted = client.delete("/agents/test-agent/versions/1")
    assert deleted.status_code == 200
    assert deleted.json == {
        "object": "agent.version.deleted", "name": "test-agent",
        "version": "1", "deleted": True,
    }
    assert client.delete("/agents/test-agent/versions/1").data == deleted.data


def test_responses_report_a_terminal_status(client):
    """Instrumentation reads `status` to know the response finished."""
    response = client.post(
        "/v1/responses", json={"model": "gpt-4o-mini", "input": "hi"}
    )

    assert response.json["status"] == "completed"


def test_responses_agent_reference_suppresses_client_function_calls(client):
    body = {
        "model": "gpt-4o-mini",
        "input": "weather?",
        "tools": [{"type": "function", "name": "get_weather"}],
        "store": False,
    }
    direct = _post_deterministically(client, "/v1/responses", body).json
    assert [item["type"] for item in direct["output"]] == ["function_call"]
    assert direct["output"][0]["name"] == "get_weather"
    hosted = _post_deterministically(client, "/v1/responses", {
        **body, "agent_reference": {"name": "weather-agent", "version": "1"},
    }).json
    assert hosted["tools"] == body["tools"]
    assert hosted["status"] == "completed"
    assert [item["type"] for item in hosted["output"]] == ["message"]
    assert hosted["output"][0]["role"] == "assistant"
    assert hosted["output"][0]["content"][0]["type"] == "output_text"
    assert hosted["output"][0]["content"][0]["text"] == "This is a response from the mock server."


def test_openai_compaction_output_is_stored(client, monkeypatch):
    monkeypatch.setattr(openai, "_STORED_RESPONSES", {})
    body = {
        "model": "test-model", "input": "compact",
        "context_management": [{"type": "compaction"}],
    }
    response = _post_deterministically(client, "/v1/responses", body)
    result = response.json
    assert result["status"] == "completed"
    assert result["model"] == "test-model"
    assert result["output"][0]["content"][0]["text"] == "Great question. Here is Jevons Paradox in simple terms."
    assert result["output"][1] == {
        "type": "compaction", "id": "cmp-mock-001",
        "encrypted_content": "opaque encrypted compaction state from a prior turn",
        "created_by": "server",
    }
    fetched = client.get(f"/v1/responses/{result['id']}")
    assert fetched.status_code == 200
    assert fetched.json == result


def test_openai_failed_fetched_response(client):
    path = "/v1/responses/resp-failed-test"
    response = client.get(path)
    assert response.status_code == 200
    assert client.get(path).data == response.data
    assert response.json["id"] == "resp-failed-test"
    assert response.json["status"] == "failed"
    assert response.json["output"] == []
    assert response.json["usage"] is None
    assert response.json["error"] == {
        "code": "server_error", "message": "The model failed to generate a response.",
    }


@pytest.mark.parametrize("endpoint", ["/v1/responses", "/openai/v1/responses"])
def test_background_responses_complete_after_the_first_fetch(client, endpoint):
    """Polling a background response finds it running, then completed."""
    body = {
        "model": "gpt-4o-mini",
        "input": "hi",
        "background": True,
    }
    created = client.post(endpoint, json=body)
    assert created.status_code == 200
    queued = created.json
    assert queued["status"] == "queued"
    assert queued["output"] == []
    assert queued["usage"] is None

    url = f"{endpoint}/{queued['id']}"
    head = client.head(url)
    assert head.status_code == 200
    assert head.data == b""

    fetches = [client.get(url) for _ in range(3)]
    assert [fetch.status_code for fetch in fetches] == [200, 200, 200]
    running, completed = fetches[0].json, fetches[1].json
    assert running["id"] == completed["id"] == queued["id"]
    assert running["status"] == "in_progress"
    assert running["output"] == []
    assert running["usage"] is None
    foreground = client.post(endpoint, json={**body, "background": False}).json
    assert completed["status"] == "completed"
    assert completed["output"] == foreground["output"]
    assert completed["usage"] == foreground["usage"]
    assert fetches[2].data == fetches[1].data

    recreated = client.post(endpoint, json=body)
    assert recreated.status_code == 200
    assert recreated.json["id"] != queued["id"]
    assert {**recreated.json, "id": queued["id"]} == queued


@pytest.mark.parametrize("endpoint", ["/v1/responses", "/openai/v1/responses"])
def test_identical_background_creates_poll_independently(client, endpoint):
    body = {
        "model": "gpt-4o-mini",
        "input": "identical background creates",
        "background": True,
    }
    first, second = [client.post(endpoint, json=body) for _ in range(2)]
    assert first.status_code == second.status_code == 200
    assert first.json["status"] == second.json["status"] == "queued"
    first_id, second_id = first.json["id"], second.json["id"]
    assert first_id != second_id
    urls = [f"{endpoint}/{response_id}" for response_id in (first_id, second_id)]

    for url in urls:
        assert client.get(url).json["status"] == "in_progress"
    completed = [client.get(url) for url in urls]
    assert [fetch.json["status"] for fetch in completed] == ["completed", "completed"]

    third = client.post(endpoint, json=body)
    assert third.status_code == 200
    assert third.json["status"] == "queued"
    assert third.json["id"] not in (first_id, second_id)
    assert [client.get(url).data for url in urls] == [fetch.data for fetch in completed]
    assert client.get(f"{endpoint}/{third.json['id']}").json["status"] == "in_progress"


@pytest.mark.parametrize("endpoint", ["/v1/responses", "/openai/v1/responses"])
@pytest.mark.parametrize(
    ("stream", "background"), [(False, False), (True, False), (True, True)]
)
def test_stored_responses_do_not_share_pending_poll_state(
    client, endpoint, stream, background
):
    body = {
        "model": "gpt-4o-mini",
        "input": "background request",
        "store": True,
        "background": True,
    }
    queued = client.post(endpoint, json=body)
    assert queued.status_code == 200
    assert queued.json["status"] == "queued"

    other = client.post(
        endpoint,
        json={
            **body,
            "stream": stream,
            "background": background,
        },
    )
    assert other.status_code == 200
    if stream:
        event = json.loads(other.data.splitlines()[0].removeprefix(b"data: "))
        response_id = event["response"]["id"]
    else:
        assert other.json["status"] == "completed"
        response_id = other.json["id"]

    assert response_id != queued.json["id"]
    fetched = client.get(f"{endpoint}/{response_id}")
    assert fetched.status_code == 200
    assert fetched.json["status"] == "completed"
    assert fetched.json["output"]
    assert fetched.json["usage"] is not None

    polling_url = f"{endpoint}/{queued.json['id']}"
    rejected = client.get(f"{polling_url}?stream=true")
    assert rejected.status_code == 400
    assert rejected.json == {
        "error": {
            "type": "invalid_request_error",
            "message": "No resumable background stream for this response.",
        },
    }
    assert client.get(polling_url).json["status"] == "in_progress"


@pytest.mark.parametrize("endpoint", ["/v1/responses", "/openai/v1/responses"])
def test_unstored_background_response_is_not_queued(client, endpoint):
    body = {
        "model": "gpt-4o-mini",
        "input": "background request",
        "store": True,
        "background": True,
    }
    queued = client.post(endpoint, json=body)
    assert queued.status_code == 200
    assert queued.json["status"] == "queued"

    unstored = client.post(endpoint, json={**body, "store": False})
    assert unstored.status_code == 200
    assert unstored.json["status"] == "completed"

    url = f"{endpoint}/{queued.json['id']}"
    fetched = client.get(url)
    assert fetched.status_code == 200
    assert fetched.json["status"] == "in_progress"
    assert fetched.json["usage"] is None
    assert client.get(url).json["status"] == "completed"


def test_only_one_concurrent_get_observes_a_running_response(client):
    created = client.post(
        "/v1/responses",
        json={"model": "gpt-4o-mini", "input": "concurrent polling", "background": True},
    )
    assert created.status_code == 200
    assert created.json["status"] == "queued"
    url = f"/v1/responses/{created.json['id']}"
    start = Barrier(2, timeout=5)

    def fetch():
        start.wait()
        return app.test_client().get(url)

    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(fetch)
        second = pool.submit(fetch)
        fetches = [first.result(), second.result()]

    assert all(fetch.status_code == 200 for fetch in fetches)
    assert sorted(fetch.json["status"] for fetch in fetches) == [
        "completed",
        "in_progress",
    ]


# qwen-agent and other Hermes/Nous-protocol clients advertise tools inside a
# <tools> block in the system prompt and expect the call back as <tool_call>
# JSON in the assistant content — not through the `tools` request field.
def _hermes_request(*extra_messages, parameters=None):
    if parameters is None:
        parameters = {
            "type": "object",
            "properties": {
                "location": {"type": "string"},
                "days": {"type": "integer"},
                "unit": {"type": "string"},
            },
            "required": ["location", "days"],
        }
    tool = {"type": "function", "function": {"name": "get_forecast", "parameters": parameters}}
    system = (
        "Tools are listed between <tools></tools>.\n"
        f"<tools>\n{json.dumps(tool)}\n</tools>\n"
        'Return calls as <tool_call>{"name": ..., "arguments": ...}</tool_call>.'
    )
    return {
        "model": "qwen-max",
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": "weather in Seattle?"},
            *extra_messages,
        ],
    }


@pytest.mark.parametrize("stream", [False, True], ids=["complete", "streamed"])
@pytest.mark.parametrize(
    "parameters",
    [
        None,  # Use the JSON Schema object from _hermes_request.
        [
            {"name": "location", "type": "string", "required": True},
            {"name": "days", "type": "integer", "required": True},
            {"name": "unit", "type": "string", "required": False},
        ],
    ],
    ids=["object-parameters", "list-parameters"],
)
def test_text_protocol_tools_preserve_arguments_and_stream_termination(client, stream, parameters):
    body = {**_hermes_request(parameters=parameters), "stream": stream}
    response = _post_deterministically(client, "/v1/chat/completions", body)
    if stream:
        chunks = _chat_sse_chunks(response)
        assert all(chunk["model"] == "qwen-max" for chunk in chunks)
        assert all(chunk["object"] == "chat.completion.chunk" for chunk in chunks)
        deltas = _chat_deltas(
            chunks,
            finish_reason="stop",
            usage={"prompt_tokens": 25, "completion_tokens": 6, "total_tokens": 31},
        )
        assert all("tool_calls" not in delta for delta in deltas)
        pieces = [delta.get("content") or "" for delta in deltas]
        content = join_fragmented_text(pieces)
    else:
        choice = response.json["choices"][0]
        assert choice["finish_reason"] == "stop"
        assert not choice["message"].get("tool_calls")
        content = choice["message"]["content"]
    assert content.startswith("<tool_call>")
    assert content.endswith("</tool_call>")
    call = json.loads(content.removeprefix("<tool_call>").removesuffix("</tool_call>"))
    assert call == {"name": "get_forecast", "arguments": {"location": "Seattle", "days": 1}}


@pytest.mark.parametrize(
    "history",
    [
        {"role": "assistant", "content": '<tool_call>\n{"name": "get_forecast"}\n</tool_call>'},
        {"role": "user", "content": "<tool_response>\n70 degrees\n</tool_response>"},
    ],
    ids=["prior-call", "tool-response"],
)
def test_text_protocol_does_not_repeat_a_tool_call(client, history):
    response = _post_deterministically(client, "/v1/chat/completions", _hermes_request(history))
    choice = response.json["choices"][0]
    assert choice["finish_reason"] == "stop"
    assert not choice["message"].get("tool_calls")
    assert choice["message"]["content"] == "This is a response from the mock server."


def test_chat_reports_audio_tokens_when_audio_is_requested(client):
    response = client.post(
        "/v1/chat/completions",
        json={
            "model": "gpt-4o-audio-preview",
            "modalities": ["text", "audio"],
            "audio": {"voice": "alloy", "format": "wav"},
            "messages": [{"role": "user", "content": "hi"}],
        },
    )

    usage = response.json["usage"]
    assert usage["completion_tokens_details"]["audio_tokens"] > 0
    assert usage["prompt_tokens_details"]["audio_tokens"] == 0

    message = response.json["choices"][0]["message"]
    assert message["audio"]["transcript"]
    assert message["content"] is None


def test_chat_reports_audio_tokens_for_audio_input(client):
    response = client.post(
        "/v1/chat/completions",
        json={
            "model": "gpt-4o-audio-preview",
            "messages": [
                {
                    "role": "user",
                    "content": [{"type": "input_audio", "input_audio": {"data": WAV_AUDIO, "format": "wav"}}],
                }
            ],
        },
    )

    usage = response.json["usage"]
    assert usage["prompt_tokens_details"]["audio_tokens"] > 0
    # Text-only output was requested, so no audio is generated.
    assert usage["completion_tokens_details"]["audio_tokens"] == 0
    assert "audio" not in response.json["choices"][0]["message"]


def test_responses_reports_cache_write_tokens(client):
    response = client.post("/v1/responses", json={"model": "gpt-4o-mini", "input": "hi"})

    details = response.json["usage"]["input_tokens_details"]
    assert details["cache_write_tokens"] > 0
    assert details["cached_tokens"] > 0


@pytest.mark.parametrize(
    ("request_input", "expected_status"),
    [
        ("hi", "completed"),
        ("[MOCK_INCOMPLETE] Tell me a long story", "incomplete"),
    ],
    ids=["completed", "incomplete"],
)
def test_responses_reports_cache_writes_per_ttl(client, request_input, expected_status):
    response = client.post(
        "/v1/responses",
        json={"model": "gpt-4o-mini", "input": request_input},
    )

    assert response.json["status"] == expected_status
    details = response.json["usage"]["input_tokens_details"]
    per_ttl = details["cache_write_tokens_details"]
    assert per_ttl["ttl_30m_tokens"] > 0
    assert per_ttl["ttl_12h_tokens"] > 0
    assert (
        per_ttl["ttl_30m_tokens"] + per_ttl["ttl_12h_tokens"]
        == details["cache_write_tokens"]
    )


def test_anthropic_reports_cache_writes_per_ttl(client):
    response = client.post(
        "/v1/messages",
        json={
            "model": "claude-sonnet-4-20250514",
            "max_tokens": 100,
            "messages": [{"role": "user", "content": "hi"}],
        },
    )

    usage = response.json["usage"]
    per_ttl = usage["cache_creation"]
    assert per_ttl["ephemeral_5m_input_tokens"] > 0
    assert per_ttl["ephemeral_1h_input_tokens"] > 0
    assert (
        per_ttl["ephemeral_5m_input_tokens"]
        + per_ttl["ephemeral_1h_input_tokens"]
        == usage["cache_creation_input_tokens"]
    )


@pytest.mark.parametrize(
    ("body", "expected_parts"),
    [
        pytest.param({}, ["text"], id="text"),
        pytest.param(
            {"tools": [{"functionDeclarations": [{"name": "get_weather"}]}]},
            ["functionCall"],
            id="tool-call",
        ),
        pytest.param(
            {
                "contents": [
                    {"role": "user", "parts": [{"text": "What is the weather?"}]},
                    {"role": "model", "parts": [{"functionCall": {"name": "get_weather", "args": {}}}]},
                    {"role": "user", "parts": [{"functionResponse": {"name": "get_weather", "response": {"temp": 70}}}]},
                ],
                "tools": [{"functionDeclarations": [{"name": "get_weather"}]}],
            },
            ["text"],
            id="function-response",
        ),
        pytest.param(
            {"generationConfig": {"responseModalities": ["TEXT", "IMAGE"]}},
            ["text", "inlineData"],
            id="multimodal-output",
        ),
        pytest.param(
            {"generationConfig": {"responseMimeType": "application/json"}},
            ["text"],
            id="structured",
        ),
    ],
)
def test_vertex_reports_traffic_type_only_on_its_own_route(client, body, expected_parts):
    body = {"contents": [{"role": "user", "parts": [{"text": "What is the weather?"}]}], **body}
    config = body.get("generationConfig", {})
    model = "gemini-2.5-flash-image" if "IMAGE" in config.get("responseModalities", []) else "gemini-2.5-flash"
    route = f"models/{model}:generateContent"
    vertex = client.post(
        f"/v1/projects/test/locations/us-central1/publishers/google/{route}", json=body
    )
    gemini = client.post(f"/v1beta/{route}", json=body)

    assert vertex.status_code == gemini.status_code == 200
    vertex_body = vertex.json
    gemini_body = gemini.json
    assert vertex_body["usageMetadata"].pop("trafficType", None) == "ON_DEMAND"
    assert "trafficType" not in gemini_body["usageMetadata"]
    assert gemini_body["usageMetadata"].pop("serviceTier", None) == "standard"
    assert "serviceTier" not in vertex_body["usageMetadata"]
    assert vertex_body == gemini_body
    parts = vertex_body["candidates"][0]["content"]["parts"]
    assert [key for part in parts for key in part] == expected_parts
    if config.get("responseMimeType") == "application/json":
        assert json.loads(parts[0]["text"]) == {}
    if len(body["contents"]) > 1:
        assert vertex_body["usageMetadata"]["toolUsePromptTokenCount"] > 0


@pytest.mark.parametrize(
    ("endpoint", "expected_traffic_type"),
    [
        ("/v1beta/models/gemini-2.5-flash:generateContent", None),
        (
            "/v1/projects/test/locations/us-central1/publishers/google/models/gemini-2.5-flash:generateContent",
            "ON_DEMAND",
        ),
    ],
    ids=["gemini", "vertex"],
)
def test_google_input_media_with_text_output_reports_the_route_tier(client, endpoint, expected_traffic_type):
    response = _post_deterministically(
        client,
        endpoint,
        {
            "contents": [
                {
                    "role": "user",
                    "parts": [
                        {"text": "Describe this image."},
                        {
                            "inlineData": {
                                "mimeType": "image/png",
                                "data": (
                                    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk"
                                    "YPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
                                ),
                            },
                        },
                    ],
                },
            ],
        },
    )
    usage = response.json["usageMetadata"]
    assert usage["promptTokensDetails"] == [
        {"modality": "TEXT", "tokenCount": 25},
        {"modality": "IMAGE", "tokenCount": 258},
    ]
    assert usage["candidatesTokensDetails"] == [{"modality": "TEXT", "tokenCount": 12}]
    assert response.json["candidates"][0]["content"]["parts"] == [
        {"text": "The attached media shows a mock scene."},
    ]
    if expected_traffic_type is None:
        assert "trafficType" not in usage
    else:
        assert usage.get("trafficType") == expected_traffic_type


def test_google_reports_a_cached_and_per_modality_breakdown(client):
    response = client.post(
        "/v1beta/models/gemini-2.0-flash:generateContent",
        json={"contents": [{"role": "user", "parts": [{"text": "hi"}]}]},
    )

    assert response.json["candidates"][0]["content"]["parts"] == [
        {"text": "This is a response from the mock server."},
    ]
    usage = response.json["usageMetadata"]
    assert usage["cachedContentTokenCount"] > 0
    assert [d["modality"] for d in usage["promptTokensDetails"]] == ["TEXT"]
    assert [d["modality"] for d in usage["cacheTokensDetails"]] == ["TEXT"]
    assert [d["modality"] for d in usage["candidatesTokensDetails"]] == ["TEXT"]


def test_google_bills_tool_use_tokens_separately_from_the_prompt(client):
    tools = [{"functionDeclarations": [{"name": "get_weather"}]}]
    request = {"contents": [{"role": "user", "parts": [{"text": "weather?"}]}], "tools": tools}

    call = client.post("/v1beta/models/gemini-2.0-flash:generateContent", json=request).json
    usage = call["usageMetadata"]
    assert usage["toolUsePromptTokenCount"] > 0
    # Tool-use tokens are their own component of the total, not part of the prompt.
    expected = (
        usage["promptTokenCount"]
        + usage["candidatesTokenCount"]
        + usage["toolUsePromptTokenCount"]
        + usage["thoughtsTokenCount"]
    )
    assert usage["totalTokenCount"] == expected


@pytest.mark.parametrize("result_key", ["functionResponse", "function_response"])
def test_google_answers_in_text_once_the_tool_has_answered(client, result_key):
    answered = {
        "contents": [
            {"role": "user", "parts": [{"text": "weather?"}]},
            {"role": "model", "parts": [{"functionCall": {"name": "get_weather", "args": {}}}]},
            {"role": "user", "parts": [{result_key: {"name": "get_weather", "response": {"temp": 70}}}]},
        ],
        "tools": [{"functionDeclarations": [{"name": "get_weather"}]}],
    }

    body = client.post("/v1beta/models/gemini-2.0-flash:generateContent", json=answered).json

    parts = body["candidates"][0]["content"]["parts"]
    assert parts == [
        {"text": "This is a response from the mock server using tools."},
    ]
    assert body["usageMetadata"]["toolUsePromptTokenCount"] > 0


@pytest.mark.parametrize(
    ("part_key", "mime_key", "source_key"),
    [
        ("inlineData", "mimeType", "data"),
        ("inline_data", "mime_type", "data"),
        ("fileData", "mimeType", "fileUri"),
        ("file_data", "mime_type", "file_uri"),
    ],
    ids=["inlineData", "inline_data", "fileData", "file_data"],
)
def test_google_breaks_usage_down_by_input_modality(client, part_key, mime_key, source_key):
    if source_key == "data":
        image_data, audio_data = PNG_IMAGE, WAV_AUDIO
    else:
        files_url = "https://generativelanguage.googleapis.com/v1beta/files"
        image_data, audio_data = f"{files_url}/mockimage001", f"{files_url}/mockaudio001"
    image = {part_key: {mime_key: "image/png", source_key: image_data}}
    audio = {part_key: {mime_key: "audio/wav", source_key: audio_data}}
    response = _post_deterministically(
        client,
        "/v1beta/models/gemini-3.8-flash:generateContent",
        {"contents": [{"role": "user", "parts": [{"text": "describe"}, image, image, audio]}]},
    )

    candidate = response.json["candidates"][0]
    assert candidate["finishReason"] == "STOP"
    assert candidate["content"]["parts"] == [
        {"text": "The attached media shows a mock scene."},
    ]
    usage = response.json["usageMetadata"]
    # One entry per modality, not per part: the two images are summed.
    details = usage["promptTokensDetails"]
    assert len(details) == 3
    prompt = {detail["modality"]: detail["tokenCount"] for detail in details}
    assert prompt == {"TEXT": 25, "IMAGE": 2 * 258, "AUDIO": 120}
    assert usage["promptTokenCount"] == sum(prompt.values())
    assert usage["cachedContentTokenCount"] < usage["promptTokenCount"]
    assert usage["candidatesTokensDetails"] == [{"modality": "TEXT", "tokenCount": 12}]


@pytest.mark.parametrize(
    ("config", "parts", "token_details"),
    [
        (
            {"generationConfig": {"responseModalities": ["TEXT", "IMAGE"]}},
            [
                {"text": "The attached media shows a mock scene."},
                {"inlineData": {"mimeType": "image/png", "data": "bW9jaw=="}},
            ],
            [{"modality": "TEXT", "tokenCount": 12}, {"modality": "IMAGE", "tokenCount": 1290}],
        ),
        (
            {"generation_config": {"response_modalities": ["AUDIO"]}},
            [{"inlineData": {"mimeType": "audio/wav", "data": "bW9jaw=="}}],
            [{"modality": "AUDIO", "tokenCount": 240}],
        ),
    ],
    ids=["text-and-image", "audio"],
)
def test_google_media_output_reports_parts_and_token_breakdown(client, config, parts, token_details):
    response = _post_deterministically(client, "/v1beta/models/gemini-2.0-flash:generateContent", {
        "contents": [{"role": "user", "parts": [{"text": "generate media"}]}],
        **config,
    })
    candidate = response.json["candidates"][0]
    assert candidate["finishReason"] == "STOP"
    assert candidate["content"] == {"role": "model", "parts": parts}
    usage = response.json["usageMetadata"]
    assert usage["promptTokenCount"] == 25
    assert usage["cachedContentTokenCount"] == 12
    assert usage["promptTokensDetails"] == [{"modality": "TEXT", "tokenCount": 25}]
    assert usage["cacheTokensDetails"] == [{"modality": "TEXT", "tokenCount": 12}]
    assert usage["candidatesTokensDetails"] == token_details
    assert usage["candidatesTokenCount"] == sum(detail["tokenCount"] for detail in token_details)
    assert usage["totalTokenCount"] == usage["promptTokenCount"] + usage["candidatesTokenCount"]


@pytest.mark.parametrize(
    ("declarations_key", "schema_key"),
    [
        ("functionDeclarations", "parametersJsonSchema"),
        ("functionDeclarations", "parameters_json_schema"),
        ("function_declarations", "parametersJsonSchema"),
    ],
)
def test_google_function_schema_aliases_generate_arguments(client, declarations_key, schema_key):
    response = _post_deterministically(client, "/v1beta/models/gemini-2.0-flash:generateContent", {
        "contents": [{"role": "user", "parts": [{"text": "weather?"}]}],
        "tools": [{declarations_key: [{
            "name": "get_forecast",
            schema_key: {
                "type": "object",
                "properties": {"location": {"type": "string"}, "days": {"type": "integer"}},
                "required": ["location", "days"],
            },
        }]}],
    })
    candidate = response.json["candidates"][0]
    assert candidate["finishReason"] == "STOP"
    assert candidate["content"]["parts"] == [{
        "functionCall": {
            "id": "call_mock_001", "name": "get_forecast",
            "args": {"location": "Seattle", "days": 1},
        },
    }]


@pytest.mark.parametrize(
    ("path", "mimetype", "traffic_type"),
    [
        (
            "/v1beta/models/gemini-2.0-flash:streamGenerateContent",
            "application/x-ndjson",
            None,
        ),
        (
            "/v1/projects/p/locations/us-central1/publishers/google/models/gemini-2.0-flash:streamGenerateContent",
            "application/json",
            "ON_DEMAND",
        ),
        (
            "/v1/projects/p/locations/us-central1/publishers/google/models/gemini-2.0-flash:streamGenerateContent?alt=sse",
            "text/event-stream",
            "ON_DEMAND",
        ),
    ],
    ids=["gemini-v1beta", "vertex-rest", "vertex-sse"],
)
def test_google_stream_reports_text_completion_usage_and_identity(
    client, path, mimetype, traffic_type
):
    response = client.post(path, json={"contents": [{"role": "user", "parts": [{"text": "hi"}]}]})
    assert response.status_code == 200
    assert response.mimetype == mimetype

    if mimetype == "text/event-stream":
        chunks = [json.loads(_sse_value(block, "data")) for block in _sse_blocks(response)]
    elif mimetype == "application/x-ndjson":
        chunks = [json.loads(line) for line in response.get_data(as_text=True).splitlines()]
    else:
        chunks = response.get_json()

    response_id = chunks[0]["responseId"]
    assert response_id
    candidates = []
    pieces = []
    previous_count = 0
    for chunk in chunks:
        assert chunk["responseId"] == response_id
        assert chunk["modelVersion"] == "gemini-2.0-flash"
        (candidate,) = chunk["candidates"]
        assert candidate["index"] == 0
        assert candidate["content"]["role"] == "model"
        count = chunk["usageMetadata"]["candidatesTokenCount"]
        assert type(count) is int
        assert previous_count <= count <= 12
        previous_count = count
        expected_usage = {
            "promptTokenCount": 25,
            "candidatesTokenCount": count,
            "thoughtsTokenCount": 3,
            "totalTokenCount": 28 + count,
        }
        if traffic_type is not None and chunk is chunks[-1]:
            expected_usage["trafficType"] = traffic_type
        elif traffic_type is None and chunk is chunks[-1]:
            expected_usage["serviceTier"] = "standard"
        assert chunk["usageMetadata"] == expected_usage
        candidates.append(candidate)
        pieces.append("".join(part["text"] for part in candidate["content"]["parts"]))
    assert join_fragmented_text(pieces) == "This is a mock streamed response."
    assert not any(candidate.get("finishReason") for candidate in candidates[:-1])
    assert candidates[-1]["finishReason"] == "STOP"
    assert chunks[-1]["usageMetadata"]["candidatesTokenCount"] == 12


@pytest.mark.parametrize(
    ("requested", "expected"),
    [
        (None, "standard"),
        ("standard", "standard"),
        ("flex", "flex"),
        ("priority", "priority"),
    ],
)
@pytest.mark.parametrize("stream", [False, True], ids=["sync", "stream"])
def test_google_generate_content_reports_service_tier(
    client, stream, requested, expected
):
    action = "streamGenerateContent" if stream else "generateContent"
    body = {"contents": [{"role": "user", "parts": [{"text": "hi"}]}]}
    if requested is not None:
        body["serviceTier"] = requested
    response = _post_deterministically(
        client, f"/v1beta/models/gemini-2.5-flash:{action}", body
    )
    if stream:
        chunks = [json.loads(line) for line in response.get_data(as_text=True).splitlines()]
        assert chunks[-1]["usageMetadata"]["serviceTier"] == expected
    else:
        assert response.json["usageMetadata"]["serviceTier"] == expected


def test_google_stream_generate_content_tool_calling_round_trip(client):
    tools = [
        {
            "functionDeclarations": [
                {
                    "name": "get_current_weather",
                    "parameters": {
                        "type": "OBJECT",
                        "properties": {"location": {"type": "STRING"}},
                        "required": ["location"],
                    },
                }
            ]
        }
    ]
    first = _post_deterministically(
        client,
        "/v1beta/models/gemini-2.0-flash:streamGenerateContent",
        {
            "contents": [{"role": "user", "parts": [{"text": "Weather in Seattle?"}]}],
            "tools": tools,
            "serviceTier": "flex",
        },
    )
    assert first.mimetype == "application/x-ndjson"
    first_chunks = [json.loads(line) for line in first.get_data(as_text=True).splitlines()]
    assert first_chunks[0]["candidates"][0]["content"]["parts"][0]["functionCall"] == {
        "id": "call_mock_001",
        "name": "get_current_weather",
        "args": {"location": "Seattle"},
    }
    assert first_chunks[-1]["candidates"][0]["finishReason"] == "STOP"
    assert first_chunks[-1]["usageMetadata"]["serviceTier"] == "flex"

    second = _post_deterministically(
        client,
        "/v1beta/models/gemini-2.0-flash:streamGenerateContent",
        {
            "contents": [
                {"role": "user", "parts": [{"text": "Weather in Seattle?"}]},
                {
                    "role": "model",
                    "parts": [
                        {
                            "functionCall": {
                                "id": "call_mock_001",
                                "name": "get_current_weather",
                                "args": {"location": "Seattle"},
                            }
                        }
                    ],
                },
                {
                    "role": "user",
                    "parts": [
                        {
                            "functionResponse": {
                                "id": "call_mock_001",
                                "name": "get_current_weather",
                                "response": {"weather": "70F and sunny"},
                            }
                        }
                    ],
                },
            ],
            "tools": tools,
        },
    )
    second_chunks = [json.loads(line) for line in second.get_data(as_text=True).splitlines()]
    pieces = [
        part["text"]
        for chunk in second_chunks
        for part in chunk["candidates"][0]["content"]["parts"]
    ]
    assert join_fragmented_text(pieces) == "This is a mock streamed response."


def test_ollama_chat_calls_an_offered_tool(client):
    """Ollama carries the arguments as an object, not as a JSON string."""
    response = client.post(
        "/api/chat",
        json={
            "model": "llama3.2",
            "messages": [{"role": "user", "content": "weather in Seattle?"}],
            "stream": False,
            "tools": [
                {
                    "type": "function",
                    "function": {
                        "name": "get_current_weather",
                        "parameters": {
                            "type": "object",
                            "properties": {"location": {"type": "string"}},
                        },
                    },
                }
            ],
        },
    )
    call = response.json["message"]["tool_calls"][0]
    assert call["function"]["name"] == "get_current_weather"
    assert call["function"]["arguments"] == {"location": "Seattle"}


def test_ollama_chat_answers_once_the_tool_has_replied(client):
    response = client.post(
        "/api/chat",
        json={
            "model": "llama3.2",
            "messages": [
                {"role": "user", "content": "weather in Seattle?"},
                {"role": "tool", "content": "70 degrees"},
            ],
            "stream": False,
            "tools": [{"type": "function", "function": {"name": "get_current_weather"}}],
        },
    )
    assert "tool_calls" not in response.json["message"]
    assert response.json["done_reason"] == "stop"


def _ollama_streamed_text(response, model):
    events = _ollama_chat_events(response)
    assert all(event["model"] == model for event in events)
    final = events[-1]
    assert final["done_reason"] == "stop"
    assert final["prompt_eval_count"] == 25
    assert final["eval_count"] == 12
    return join_fragmented_text([event["message"]["content"] for event in events])


@pytest.mark.parametrize("stream_option", [{}, {"stream": True}], ids=["default", "explicit"])
def test_ollama_streams_newline_delimited_json(client, stream_option):
    """Ollama streams NDJSON, not SSE, and only the last line is done."""
    model = "test-llama"
    response = _post_deterministically(
        client,
        "/api/chat",
        {"model": model, "messages": [{"role": "user", "content": "hi"}], **stream_option},
    )
    assert _ollama_streamed_text(response, model).strip() == "This is a response from the mock server."


def test_ollama_tool_call_stream_matches_non_streaming_response(client):
    path = "/api/chat"
    model = "llama3.2"
    body = {
        "model": model, "messages": [{"role": "user", "content": "weather?"}],
        "tools": [{"type": "function", "function": {
            "name": "get_weather", "parameters": {
                "type": "object", "properties": {"location": {"type": "string"}},
                "required": ["location"],
            },
        }}],
    }
    complete = _post_deterministically(client, path, {**body, "stream": False}).json
    streamed = _post_deterministically(client, path, {**body, "stream": True})
    events = _ollama_chat_events(streamed)
    assert all(event["model"] == model for event in events)
    assert all(event["message"]["role"] == "assistant" for event in events)
    assert "".join(event["message"]["content"] for event in events) == complete["message"]["content"]
    calls = [
        call for event in events
        for call in event["message"].get("tool_calls", [])
    ]
    assert calls == complete["message"]["tool_calls"]
    assert calls == [{
        "function": {"name": "get_weather", "arguments": {"location": "Seattle"}},
    }]
    assert events[-1] == {**complete, "message": {"role": "assistant", "content": ""}}
    assert events[-1]["prompt_eval_count"] == 50
    assert events[-1]["eval_count"] == 20


@pytest.mark.parametrize("stream", [False, True], ids=["non-streaming", "streaming"])
def test_ollama_answers_a_format_request_with_that_schema(client, stream):
    """`format` carries the schema itself, so the answer is built from it."""
    model = "llama3.2"
    response = _post_deterministically(
        client,
        "/api/chat",
        {
            "model": model,
            "messages": [{"role": "user", "content": "weather in Portland?"}],
            "stream": stream,
            "format": PORTLAND_FORECAST_SCHEMA,
            "tools": [],
        },
    )
    if stream:
        content = _ollama_streamed_text(response, model)
    else:
        content = response.json["message"]["content"]
    assert json.loads(content) == {"location": "Portland", "temperature": 17}


def test_ollama_embeddings_answer_one_vector_per_input(client):
    response = client.post(
        "/api/embed",
        json={"model": "nomic-embed-text", "input": ["one", "two"], "dimensions": 64},
    )
    assert len(response.json["embeddings"]) == 2
    assert len(response.json["embeddings"][0]) == 64
    assert response.json["prompt_eval_count"] == 16


def test_cohere_v1_chat_response(client):
    response = _post_deterministically(client, "/v1/chat", {"model": "command-r", "message": "hi"})
    assert response.json == {
        "text": "This is a response from the mock server.",
        "generation_id": "cohere-mock-001", "finish_reason": "COMPLETE",
        "meta": {
            "tokens": {"input_tokens": 25, "output_tokens": 12},
            "billed_units": {"input_tokens": 25, "output_tokens": 12},
        },
    }


def test_cohere_v1_embeddings_response(client):
    result = _post_deterministically(client, "/v1/embed", {
        "model": "embed-english-v3.0", "texts": ["hi", "there"],
        "input_type": "search_document",
    }).json
    vectors = result.pop("embeddings")
    assert isinstance(vectors, list) and len(vectors) == 2
    for vector in vectors:
        assert isinstance(vector, list) and vector
        assert all(isinstance(value, float) for value in vector)
    assert result == {
        "response_type": "embeddings_floats", "id": "cohere-embed-mock-001",
        "texts": ["hi", "there"],
        "meta": {"api_version": {"version": "1"}, "billed_units": {"input_tokens": 16}},
    }


def test_cohere_chat_calls_an_offered_tool(client):
    """Cohere narrates the call in a tool_plan field of its own."""
    response = client.post(
        "/v2/chat",
        json={
            "model": "command-a-03-2025",
            "messages": [{"role": "user", "content": "weather in Seattle?"}],
            "tools": [
                {
                    "type": "function",
                    "function": {
                        "name": "get_current_weather",
                        "parameters": {
                            "type": "object",
                            "properties": {"location": {"type": "string"}},
                        },
                    },
                }
            ],
        },
    )
    call = response.json["message"]["tool_calls"][0]
    assert call["function"]["name"] == "get_current_weather"
    assert json.loads(call["function"]["arguments"]) == {"location": "Seattle"}
    assert response.json["message"]["tool_plan"]
    assert response.json["finish_reason"] == "TOOL_CALL"


def test_cohere_chat_answers_once_the_tool_has_replied(client):
    response = client.post(
        "/v2/chat",
        json={
            "model": "command-a-03-2025",
            "messages": [
                {"role": "user", "content": "weather in Seattle?"},
                {"role": "tool", "tool_call_id": "x", "content": "70 degrees"},
            ],
            "tools": [{"type": "function", "function": {"name": "get_current_weather"}}],
        },
    )
    assert "tool_calls" not in response.json["message"]
    assert response.json["finish_reason"] == "COMPLETE"


def _assert_cohere_message_end(event, finish_reason, *, input_tokens, output_tokens):
    assert event["type"] == "message-end"
    assert event["delta"]["finish_reason"] == finish_reason
    usage = event["delta"]["usage"]
    for key in ("billed_units", "tokens"):
        assert usage[key]["input_tokens"] == input_tokens
        assert usage[key]["output_tokens"] == output_tokens


def _cohere_streamed_text(response):
    start, content_start, *deltas, content_end, end = _named_sse_events(response)
    assert start["type"] == "message-start"
    assert content_start["type"] == "content-start"
    assert all(event["type"] == "content-delta" for event in deltas)
    assert content_end["type"] == "content-end"
    assert all(event["index"] == 0 for event in (content_start, *deltas, content_end))
    _assert_cohere_message_end(end, "COMPLETE", input_tokens=25, output_tokens=12)
    return join_fragmented_text([
        event["delta"]["message"]["content"]["text"] for event in deltas
    ])


def test_cohere_chat_streams_the_same_answer_it_would_return(client):
    streamed = _post_deterministically(
        client,
        "/v2/chat",
        {
            "model": "command-a-03-2025",
            "messages": [{"role": "user", "content": "hi"}],
            "stream": True,
        },
    )
    assert _cohere_streamed_text(streamed).strip() == "This is a response from the mock server."


def test_cohere_streams_a_tool_call_it_would_have_returned(client):
    """The streamed call has to reassemble into the non-streamed one."""
    streamed = _post_deterministically(
        client,
        "/v2/chat",
        {
            "model": "command-a-03-2025",
            "messages": [{"role": "user", "content": "weather in Seattle?"}],
            "stream": True,
            "tools": [
                {
                    "type": "function",
                    "function": {
                        "name": "get_current_weather",
                        "parameters": {
                            "type": "object",
                            "properties": {"location": {"type": "string"}},
                        },
                    },
                }
            ],
        },
    )
    events = _named_sse_events(streamed)
    call_index = [event["type"] for event in events].index("tool-call-start")
    start, *plan = events[:call_index]
    call_start, *deltas, call_end, end = events[call_index:]
    assert start["type"] == "message-start"
    assert plan and all(event["type"] == "tool-plan-delta" for event in plan)
    assert "".join(event["delta"]["message"]["tool_plan"] for event in plan)
    assert deltas and all(event["type"] == "tool-call-delta" for event in deltas)
    assert call_end["type"] == "tool-call-end"
    assert all(event["index"] == 0 for event in (call_start, *deltas, call_end))
    call = call_start["delta"]["message"]["tool_calls"]
    assert call["function"]["name"] == "get_current_weather"
    arguments = "".join(
        event["delta"]["message"]["tool_calls"]["function"]["arguments"]
        for event in (call_start, *deltas)
    )
    assert json.loads(arguments) == {"location": "Seattle"}
    _assert_cohere_message_end(end, "TOOL_CALL", input_tokens=50, output_tokens=20)


@pytest.mark.parametrize("stream", [False, True], ids=["non-streaming", "streaming"])
def test_cohere_answers_a_json_object_request_with_its_schema(client, stream):
    response = _post_deterministically(
        client,
        "/v2/chat",
        {
            "model": "command-a-03-2025",
            "messages": [{
                "role": "user",
                "content": "Return the weather in Portland as a JSON object.",
            }],
            "stream": stream,
            "response_format": {
                "type": "json_object",
                "json_schema": PORTLAND_FORECAST_SCHEMA,
            },
        },
    )
    if stream:
        content = _cohere_streamed_text(response)
    else:
        content = response.json["message"]["content"][0]["text"]
    assert json.loads(content) == {"location": "Portland", "temperature": 17}


def test_cohere_embeddings_answer_one_vector_per_input(client):
    response = client.post(
        "/v2/embed",
        json={
            "model": "embed-v4.0",
            "texts": ["one", "two"],
            "input_type": "search_document",
            "embedding_types": ["float"],
            "output_dimension": 512,
        },
    )
    vectors = response.json["embeddings"]["float"]
    assert len(vectors) == 2
    assert all(len(vector) == 512 for vector in vectors)


@pytest.mark.parametrize("interaction_id", ["interaction-fetch-1", "interaction-fetch-2"])
def test_google_fetches_a_completed_interaction(
    client: FlaskClient, interaction_id: str
) -> None:
    response = client.get(f"/v1beta/interactions/{interaction_id}")
    assert response.status_code == 200
    interaction = response.json
    assert interaction["id"] == interaction_id
    assert interaction["status"] == "completed"
    assert interaction["model"] == "gemini-2.0-flash"
    assert interaction["steps"] == [
        {
            "type": "model_output",
            "content": [
                {
                    "type": "text",
                    "text": "This is a response from the mock interactions server.",
                }
            ],
        }
    ]
    assert interaction["usage"]["total_input_tokens"] == 12
    assert interaction["usage"]["total_output_tokens"] == 8


def test_google_interaction_create_preserves_request_fields(
    client: FlaskClient,
) -> None:
    response = client.post(
        "/v1beta/interactions",
        json={
            "model": "gemini-2.5-flash",
            "input": "hi",
            "previous_interaction_id": "interaction-previous",
        },
    )
    assert response.status_code == 200
    assert response.json["model"] == "gemini-2.5-flash"
    assert response.json["previous_interaction_id"] == "interaction-previous"


def test_chat_reports_an_explicit_zero_for_an_empty_completion(client):
    body = {"model": "gpt-4.1-nano", "messages": [{"role": "user", "content": "[MOCK_EMPTY_COMPLETION] hi"}]}
    first = client.post("/v1/chat/completions", json=body)
    assert first.status_code == 200
    assert first.json["model"] == "gpt-4.1-nano"
    assert first.json["choices"][0]["message"]["content"] == ""
    assert first.json["usage"]["completion_tokens"] == 0
    assert first.json["usage"]["prompt_tokens"] == first.json["usage"]["total_tokens"]
    assert client.post("/v1/chat/completions", json=body).data == first.data


def test_chat_rejects_a_bad_request_without_usage(client):
    body = {"model": "gpt-4o-mini", "messages": [{"role": "user", "content": "[MOCK_BAD_REQUEST] hi"}]}
    first = client.post("/v1/chat/completions", json=body)
    assert first.status_code == 400
    assert first.json["error"]["type"] == "invalid_request_error"
    assert "usage" not in first.json
    assert client.post("/v1/chat/completions", json=body).data == first.data


def test_streaming_chat_honours_the_empty_completion_and_bad_request_sentinels(client):
    empty = {"model": "gpt-4o-mini", "stream": True,
             "messages": [{"role": "user", "content": "[MOCK_EMPTY_COMPLETION] hi"}]}
    response = client.post("/v1/chat/completions", json=empty)
    chunks = [json.loads(line[6:]) for line in response.get_data(as_text=True).splitlines()
              if line.startswith("data: {")]
    assert "".join(c["choices"][0]["delta"].get("content") or "" for c in chunks) == ""
    assert chunks[-1]["usage"]["completion_tokens"] == 0
    assert client.post("/v1/chat/completions", json=empty).data == response.data
    with_tools = {**empty, "tools": [{"type": "function", "function": {"name": "get_weather", "parameters": {}}}]}
    streamed = client.post("/v1/chat/completions", json=with_tools).get_data(as_text=True)
    assert "tool_calls" not in streamed and '"completion_tokens": 0' in streamed.replace('":0', '": 0')

    rejected = {"model": "gpt-4o-mini", "stream": True,
                "messages": [{"role": "user", "content": "[MOCK_BAD_REQUEST] hi"}]}
    response = client.post("/v1/chat/completions", json=rejected)
    assert response.status_code == 400
    assert response.json["error"]["type"] == "invalid_request_error"


@pytest.mark.parametrize("stream", [False, True])
@pytest.mark.parametrize("marker", ["[MOCK_EMPTY_COMPLETION]", "[MOCK_BAD_REQUEST]"])
def test_chat_sentinels_only_read_the_last_user_message(client, marker, stream):
    history = [
        {"role": "system", "content": f"Quote {marker} if asked."},
        {"role": "user", "content": f"{marker} hi"},
        {"role": "assistant", "content": f"You said {marker}."},
        {"role": "user", "content": "hello again"},
    ]
    response = client.post("/v1/chat/completions",
                           json={"model": "gpt-4o-mini", "stream": stream, "messages": history})
    assert response.status_code == 200
    text = response.get_data(as_text=True).replace('":0', '": 0')
    assert '"completion_tokens": 0' not in text


def _smolagents_request(*extra_messages):
    def tool(name, properties):
        return {
            "type": "function",
            "function": {
                "name": name,
                "parameters": {"type": "object", "properties": properties, "required": list(properties)},
            },
        }

    return {
        "model": "gpt-4o-mini",
        "tool_choice": "required",
        "tools": [tool("get_weather", {"location": {"type": "string"}}), tool("final_answer", {"answer": {"type": "string"}})],
        "messages": [
            {"role": "system", "content": [{"type": "text", "text": "You are an expert assistant."}]},
            {"role": "user", "content": [{"type": "text", "text": "New task:\nweather in Seattle?"}]},
            *extra_messages,
        ],
    }


def test_smolagents_gets_the_first_tool_before_any_observation(client):
    response = client.post("/v1/chat/completions", json=_smolagents_request())

    call = response.json["choices"][0]["message"]["tool_calls"][0]
    assert call["function"]["name"] == "get_weather"


@pytest.mark.parametrize("stream", [False, True], ids=["json", "sse"])
def test_smolagents_gets_final_answer_after_an_observation(client, stream):
    body = _smolagents_request(
        {"role": "assistant", "content": [{"type": "text", "text": "Calling tools:\n[{'id': 'call_mock_001'}]"}]},
        {"role": "user", "content": [{"type": "text", "text": "Observation:\n70 degrees"}]},
    )
    if stream:
        body["stream"] = True
    response = _post_deterministically(client, "/v1/chat/completions", body)

    if stream:
        calls = streamed_tool_calls(
            chunk["choices"][0]["delta"].get("tool_calls", [])
            for chunk in _chat_sse_chunks(response)
        )
        assert set(calls) == {0}
        call = calls[0]
    else:
        [call] = response.json["choices"][0]["message"]["tool_calls"]
    assert call["function"]["name"] == "final_answer"
    assert json.loads(call["function"]["arguments"]) == {"answer": "mock-answer"}
    assert call["id"] == "call_mock_002"


def test_agentcore_evaluate_result_matches_the_evaluator_rating_scale(client):
    evaluator = client.get("/evaluators/eval-mock-0123456789").json
    scale = evaluator["evaluatorConfig"]["llmAsAJudge"]["ratingScale"]["numerical"]

    span = {"traceId": "4bf92f3577b34da6a3ce929d0e0e4736", "attributes": {"session.id": "session-001"}}
    response = client.post(
        "/evaluations/evaluate/eval-mock-0123456789",
        json={"evaluationInput": {"sessionSpans": [span]}},
    )
    (result,) = response.json["evaluationResults"]

    assert result["evaluatorId"] == evaluator["evaluatorId"]
    assert result["evaluatorName"] == evaluator["evaluatorName"]
    assert (result["value"], result["label"]) in {(entry["value"], entry["label"]) for entry in scale}
    assert result["explanation"]
    assert result["context"] == {
        "spanContext": {"sessionId": "session-001", "traceId": "4bf92f3577b34da6a3ce929d0e0e4736"}
    }


@pytest.mark.parametrize(
    ("prompt", "finish_reason"),
    [
        ("hi", "stop"),
        ("[MOCK_INCOMPLETE] hi", "length"),
        ("[MOCK_CONTENT_FILTER] hi", "content_filter"),
        ("[MOCK_EMPTY_COMPLETION] hi", "stop"),
    ],
)
def test_openai_streaming_json_schema_respects_completion_triggers(client, prompt, finish_reason):
    schema = {
        "type": "object",
        "properties": {
            "location": {"type": "string", "enum": ["Portland"]},
            "temperature": {"type": "integer", "enum": [17]},
        },
        "required": ["location", "temperature"],
        "additionalProperties": False,
    }
    response = client.post(
        "/v1/chat/completions",
        json={
            "model": "gpt-4o-mini",
            "messages": [{"role": "user", "content": prompt}],
            "stream": True,
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "forecast", "strict": True, "schema": schema},
            },
        },
    )

    assert response.status_code == 200
    chunks = _chat_sse_chunks(response)
    assert all(chunk["object"] == "chat.completion.chunk" for chunk in chunks)
    empty = prompt.startswith("[MOCK_EMPTY_COMPLETION]")
    completion_tokens = 0 if empty else 6
    deltas = _chat_deltas(
        chunks,
        finish_reason=finish_reason,
        usage={
            "prompt_tokens": 25,
            "completion_tokens": completion_tokens,
            "total_tokens": 25 + completion_tokens,
        },
    )
    pieces = [delta.get("content") or "" for delta in deltas]
    content = "".join(pieces) if empty else join_fragmented_text(pieces)
    if prompt == "hi":
        parsed = json.loads(content)
        assert parsed == {"location": "Portland", "temperature": 17}
        assert type(parsed["temperature"]) is int
    else:
        assert content == ("" if empty else "This is a mock streamed response.")


@pytest.mark.parametrize(
    "path",
    [
        "/v1/completions",
        "/openai/v1/completions",
        "/openai/deployments/my-dep/completions",
        "/completions",
    ],
)
def test_openai_legacy_completion(client, path):
    body = {
        "model": "davinci-002",
        "prompt": "Say this is a test",
        "max_tokens": 16,
    }
    response = _post_deterministically(client, path, body)
    result = response.json
    assert result["object"] == "text_completion"
    assert result["model"] == "davinci-002"
    assert result["choices"] == [
        {
            "index": 0,
            "text": "This is a response from the mock server.",
            "logprobs": None,
            "finish_reason": "stop",
        }
    ]
    assert result["usage"] == {
        "prompt_tokens": 5,
        "completion_tokens": 9,
        "total_tokens": 14,
    }


@pytest.mark.parametrize(
    ("stream_options", "expect_usage"),
    [
        (None, False),
        ({"include_usage": False}, False),
        ({"include_usage": True}, True),
    ],
    ids=["default", "no_usage", "usage"],
)
def test_openai_legacy_completion_stream(client, stream_options, expect_usage):
    body = {
        "model": "davinci-002",
        "prompt": "Say this is a test",
        "stream": True,
    }
    if stream_options is not None:
        body["stream_options"] = stream_options
    response = _post_deterministically(client, "/v1/completions", body)
    assert response.mimetype == "text/event-stream"
    text = response.get_data(as_text=True)
    assert text.endswith("data: [DONE]\n\n")
    chunks = [
        json.loads(line[len("data: ") :])
        for line in text.splitlines()
        if line.startswith("data: {")
    ]
    assert all(chunk["object"] == "text_completion" for chunk in chunks)
    assert all(chunk["model"] == "davinci-002" for chunk in chunks)
    choices = [choice for chunk in chunks for choice in chunk["choices"]]
    assert join_fragmented_text([choice["text"] for choice in choices]) == (
        "This is a mock streamed response."
    )
    assert [choice["finish_reason"] for choice in choices[:-1]] == [None] * (
        len(choices) - 1
    )
    assert choices[-1]["finish_reason"] == "stop"
    usage = [chunk["usage"] for chunk in chunks if "usage" in chunk]
    assert usage == (
        [{"prompt_tokens": 5, "completion_tokens": 6, "total_tokens": 11}]
        if expect_usage
        else []
    )


def test_responses_retrieve_canned_stream_prefix(client):
    resumed = client.get("/v1/responses/resp-stream-001?stream=true&starting_after=1")
    assert resumed.status_code == 200
    assert resumed.mimetype == "text/event-stream"
    events = [
        json.loads(line[len("data: ") :])
        for line in resumed.get_data(as_text=True).splitlines()
        if line.startswith("data: {")
    ]
    assert len(events) == 1
    assert events[0]["type"] == "response.completed"
    assert events[0]["sequence_number"] == 2
    assert events[0]["response"]["id"] == "resp-stream-001"
    assert events[0]["response"]["instructions"] == "You are a helpful assistant."

    not_resumable = client.get("/v1/responses/resp-mock-001?stream=true&starting_after=1")
    assert not_resumable.status_code == 400


@pytest.mark.parametrize(
    ("user_input", "expected_status"),
    [
        ("What is the weather in Seattle?", "completed"),
        ("[MOCK_INCOMPLETE] What is the weather in Seattle?", "incomplete"),
    ],
    ids=["completed", "incomplete"],
)
def test_responses_json_schema_text_format(client, user_input, expected_status):
    text_format = {
        "type": "json_schema",
        "name": "forecast",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "location": {"type": "string"},
                "temperature": {"type": "integer"},
                "conditions": {"enum": ["sunny", "cloudy", "rainy"]},
            },
            "required": ["location", "temperature", "conditions"],
            "additionalProperties": False,
        },
    }
    body = {
        "model": "gpt-4o-mini",
        "input": user_input,
        "text": {"format": text_format},
        "store": False,
    }
    response = _post_deterministically(client, "/v1/responses", body)
    result = response.json
    assert result["status"] == expected_status
    content_text = result["output"][0]["content"][0]["text"]
    if expected_status == "completed":
        assert result["text"] == {"format": text_format}
        parsed = json.loads(content_text)
        assert isinstance(parsed["location"], str)
        assert type(parsed["temperature"]) is int
        assert parsed["conditions"] in {"sunny", "cloudy", "rainy"}
    else:
        assert "text" not in result
        assert content_text == "This is a partial response from the mock server."
