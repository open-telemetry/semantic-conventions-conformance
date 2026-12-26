# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

import json

import pytest
from flask.testing import FlaskClient
from stream_text import join_fragmented_text

from genai_mock_server import app


@pytest.fixture
def client() -> FlaskClient:
    return app.test_client()


def _events(data: bytes) -> list[tuple[str, object]]:
    events = []
    for block in data.decode().strip().split("\n\n"):
        name, payload = block.split("\n")
        events.append(
            (name.removeprefix("event: "), payload.removeprefix("data: "))
        )
    return [
        (name, payload if payload == "[DONE]" else json.loads(payload))
        for name, payload in events
    ]


def test_streamed_create_sends_interaction_events(client: FlaskClient) -> None:
    body = {"model": "gemini-2.5-flash", "input": "hi", "stream": True}
    response = client.post("/v1beta/interactions", json=body)
    assert response.mimetype == "text/event-stream"
    assert response.data == client.post("/v1beta/interactions", json=body).data
    events = _events(response.data)
    names = [name for name, _ in events]
    assert names[:3] == [
        "interaction.created",
        "interaction.status_update",
        "step.start",
    ]
    assert names[-3:] == ["step.stop", "interaction.completed", "done"]
    deltas = [payload["delta"] for name, payload in events if name == "step.delta"]
    assert all(delta["type"] == "text" for delta in deltas)
    assert join_fragmented_text([delta["text"] for delta in deltas]) == (
        "This is a response from the mock interactions server."
    )
    completed = events[-2][1]["interaction"]
    assert completed["id"] == "interaction-mock-123"
    assert completed["status"] == "completed"
    assert completed["model"] == "gemini-2.5-flash"
    assert completed["service_tier"] == "standard"
    assert "previous_interaction_id" not in completed
    assert completed["usage"]["total_input_tokens"] == 12
    assert events[-1][1] == "[DONE]"


@pytest.mark.parametrize("api_version", ["v1", "v1beta"])
def test_streamed_get_sends_interaction_events(
    client: FlaskClient, api_version: str
) -> None:
    response = client.get(f"/{api_version}/interactions/fetch-1?stream=true")
    assert response.mimetype == "text/event-stream"
    events = _events(response.data)
    assert events[0][1]["interaction"]["id"] == "fetch-1"
    assert events[-2][1]["interaction"]["status"] == "completed"


@pytest.mark.parametrize("stream", [False, True], ids=["sync", "stream"])
def test_agent_interaction_names_the_agent(
    client: FlaskClient, stream: bool
) -> None:
    body: dict[str, object] = {
        "agent": "deep-research",
        "input": "hi",
        "background": True,
    }
    if stream:
        body["stream"] = True
    response = client.post("/v1beta/interactions", json=body)
    assert response.status_code == 200
    if stream:
        assert response.mimetype == "text/event-stream"
        events = _events(response.data)
        created = events[0][1]["interaction"]
        completed = events[-2][1]["interaction"]
        assert created["agent"] == "deep-research"
        assert "model" not in created
        assert completed["agent"] == "deep-research"
        assert "model" not in completed
    else:
        assert response.json["agent"] == "deep-research"
        assert "model" not in response.json


@pytest.mark.parametrize("stream", [False, True], ids=["sync", "stream"])
@pytest.mark.parametrize(
    "first_input",
    [
        "hi [MOCK_REQUIRES_CONTINUATION]",
        [
            {
                "type": "user_input",
                "content": [
                    {"type": "text", "text": "hi [MOCK_REQUIRES_CONTINUATION]"}
                ],
            }
        ],
    ],
    ids=["string-input", "structured-input"],
)
def test_continuation_marker_needs_a_second_hop(
    client: FlaskClient, stream: bool, first_input: object
) -> None:
    first_body: dict[str, object] = {
        "model": "gemini-2.5-flash",
        "input": first_input,
        "tools": [
            {
                "type": "function",
                "name": "get_weather",
                "parameters": {"type": "object", "properties": {"city": {"type": "string"}}},
            }
        ],
    }
    if stream:
        first_body["stream"] = True
    first_resp = client.post("/v1beta/interactions", json=first_body)
    assert first_resp.status_code == 200
    if stream:
        assert first_resp.mimetype == "text/event-stream"
        first = _events(first_resp.data)[-2][1]["interaction"]
    else:
        first = first_resp.json
    assert first["status"] == "requires_continuation"
    assert first["continuation_token"] == "mock-continuation-token"

    second_body: dict[str, object] = {
        "model": "gemini-2.5-flash",
        "input": first_input,
        "previous_interaction_id": first["id"],
        "continuation_token": first["continuation_token"],
    }
    if stream:
        second_body["stream"] = True
    second_resp = client.post("/v1beta/interactions", json=second_body)
    assert second_resp.status_code == 200
    if stream:
        assert second_resp.mimetype == "text/event-stream"
        second = _events(second_resp.data)[-2][1]["interaction"]
    else:
        second = second_resp.json
    assert second["id"] == "interaction-mock-continuation-2"
    assert second["id"] != first["id"]
    assert second["status"] == "completed"
    assert second["previous_interaction_id"] == first["id"]
    assert "continuation_token" not in second


@pytest.mark.parametrize("stream", [False, True], ids=["sync", "stream"])
def test_function_tool_is_called_then_answered(
    client: FlaskClient, stream: bool
) -> None:
    tools = [
        {
            "type": "function",
            "name": "get_weather",
            "parameters": {
                "type": "object",
                "properties": {"city": {"type": "string"}},
                "required": ["city"],
            },
        }
    ]
    first_body: dict[str, object] = {
        "model": "gemini-2.5-flash",
        "input": "weather?",
        "tools": tools,
    }
    if stream:
        first_body["stream"] = True
    first_resp = client.post("/v1beta/interactions", json=first_body)
    assert first_resp.status_code == 200
    expected_step = {
        "type": "function_call",
        "id": "call_mock_001",
        "name": "get_weather",
        "arguments": {"city": "mock-city"},
    }
    if stream:
        events = _events(first_resp.data)
        first = events[-2][1]["interaction"]
        step_starts = [payload["step"] for name, payload in events if name == "step.start"]
        assert step_starts == [expected_step]
    else:
        first = first_resp.json
        assert first["steps"] == [expected_step]
    assert first["status"] == "requires_action"

    second_body: dict[str, object] = {
        "model": "gemini-2.5-flash",
        "previous_interaction_id": first["id"],
        "input": [
            {
                "type": "function_result",
                "call_id": "call_mock_001",
                "name": "get_weather",
                "result": [{"type": "text", "text": "sunny"}],
            }
        ],
        "tools": tools,
    }
    if stream:
        second_body["stream"] = True
    second_resp = client.post("/v1beta/interactions", json=second_body)
    assert second_resp.status_code == 200
    if stream:
        events = _events(second_resp.data)
        assert events[-2][1]["interaction"]["status"] == "completed"
        step_starts = [payload["step"] for name, payload in events if name == "step.start"]
        assert [step["type"] for step in step_starts] == ["model_output"]
    else:
        assert second_resp.json["status"] == "completed"
        assert [step["type"] for step in second_resp.json["steps"]] == ["model_output"]


@pytest.mark.parametrize(
    ("thinking_level", "expected_thoughts"),
    [(None, 0), ("minimal", 0), ("low", 3)],
    ids=["default", "minimal", "low"],
)
def test_thinking_level_reports_thought_tokens(
    client: FlaskClient, thinking_level: str | None, expected_thoughts: int
) -> None:
    body: dict[str, object] = {"model": "gemini-2.5-flash", "input": "hi"}
    if thinking_level is not None:
        body["generation_config"] = {"thinking_level": thinking_level}
    usage = client.post("/v1beta/interactions", json=body).json["usage"]
    assert usage["total_thought_tokens"] == expected_thoughts
    assert usage["total_tokens"] == 20 + expected_thoughts


@pytest.mark.parametrize(
    ("media_type", "mime_type", "uri"),
    [
        ("image", "image/png", "https://example.com/image.png"),
        ("audio", "audio/wav", "https://example.com/audio.wav"),
        ("video", "video/mp4", "https://example.com/video.mp4"),
        ("document", "application/pdf", "https://example.com/document.pdf"),
    ],
)
def test_media_input_reports_modality_and_cached_tokens(
    client: FlaskClient, media_type: str, mime_type: str, uri: str
) -> None:
    plain_usage = client.post(
        "/v1beta/interactions",
        json={"model": "gemini-2.5-flash", "input": "describe"},
    ).json["usage"]
    assert plain_usage["total_cached_tokens"] == 0
    assert "cached_tokens_by_modality" not in plain_usage
    assert "input_tokens_by_modality" not in plain_usage

    usage = client.post(
        "/v1beta/interactions",
        json={
            "model": "gemini-2.5-flash",
            "input": [
                {
                    "type": "user_input",
                    "content": [
                        {"type": "text", "text": "describe"},
                        {"type": media_type, "mime_type": mime_type, "uri": uri},
                    ],
                }
            ],
        },
    ).json["usage"]
    assert usage["total_cached_tokens"] == 6
    assert usage["cached_tokens_by_modality"] == [
        {"modality": "text", "tokens": 6}
    ]
    input_modalities = {
        entry["modality"]: entry["tokens"]
        for entry in usage["input_tokens_by_modality"]
    }
    assert input_modalities["text"] == 12
    assert input_modalities[media_type] > 0
    assert usage["total_input_tokens"] == sum(input_modalities.values())
    assert usage["output_tokens_by_modality"] == [
        {"modality": "text", "tokens": usage["total_output_tokens"]}
    ]


@pytest.mark.parametrize(
    ("requested", "expected"),
    [
        (None, "standard"),
        ("standard", "standard"),
        ("flex", "flex"),
        ("priority", "priority"),
        ("deferred", "deferred"),
    ],
)
@pytest.mark.parametrize("stream", [False, True], ids=["sync", "stream"])
def test_interactions_reports_service_tier(
    client: FlaskClient, stream: bool, requested: str | None, expected: str
) -> None:
    body: dict[str, object] = {"model": "gemini-2.5-flash", "input": "hi"}
    if requested is not None:
        body["service_tier"] = requested
    if stream:
        body["stream"] = True
    response = client.post("/v1beta/interactions", json=body)
    assert response.status_code == 200
    if stream:
        events = _events(response.data)
        assert events[-2][1]["interaction"]["service_tier"] == expected
    else:
        assert response.json["service_tier"] == expected
