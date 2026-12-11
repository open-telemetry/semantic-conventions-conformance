# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

import json

import pytest
from flask.testing import FlaskClient

from genai_mock_server import app


@pytest.fixture
def client() -> FlaskClient:
    return app.test_client()


def _sse_events(raw: str) -> list[dict]:
    return [
        json.loads(line[6:])
        for line in raw.splitlines()
        if line.startswith("data: {")
    ]


@pytest.mark.parametrize("endpoint", ["/v1/responses", "/openai/v1/responses"])
@pytest.mark.parametrize(
    "request_input",
    [
        "[MOCK_INCOMPLETE] Tell me a long story",
        [{"role": "user", "content": "[MOCK_INCOMPLETE] Tell me a long story"}],
        [
            {
                "role": "user",
                "content": [{"type": "input_text", "text": "[MOCK_INCOMPLETE] Tell me a long story"}],
            }
        ],
    ],
    ids=["string", "message-string", "message-parts"],
)
def test_responses_incomplete_sentinel(
    client: FlaskClient, endpoint: str, request_input
) -> None:
    body = {
        "model": "gpt-4o-mini",
        "input": request_input,
        "tools": [{"type": "function", "name": "get_weather", "parameters": {}}],
    }
    first = client.post(endpoint, json=body)
    assert first.status_code == 200
    assert client.post(endpoint, json=body).data == first.data
    result = first.json
    assert result["status"] == "incomplete"
    assert result["incomplete_details"] == {"reason": "max_output_tokens"}
    assert result["model"] == "gpt-4o-mini"
    assert result["output"][0]["type"] == "message"
    assert result["output"][0]["status"] == "incomplete"
    assert result["output"][0]["content"][0]["text"]
    assert result["usage"]["input_tokens"] > 0
    assert result["usage"]["output_tokens"] > 0

    fetched = client.get(f"{endpoint}/{result['id']}")
    assert fetched.status_code == 200
    assert fetched.json["status"] == "incomplete"
    assert fetched.json["incomplete_details"] == {"reason": "max_output_tokens"}


@pytest.mark.parametrize("endpoint", ["/v1/responses", "/openai/v1/responses"])
def test_responses_incomplete_sentinel_streaming(client: FlaskClient, endpoint: str) -> None:
    body = {"model": "gpt-4o-mini", "input": "[MOCK_INCOMPLETE] hi", "stream": True}
    first = client.post(endpoint, json=body)
    assert first.status_code == 200
    assert client.post(endpoint, json=body).data == first.data
    events = _sse_events(first.get_data(as_text=True))
    assert "incomplete_details" not in events[0]["response"]
    assert "incomplete_details" not in events[1]["response"]
    assert events[-1]["type"] == "response.incomplete"
    assert events[-1]["response"]["status"] == "incomplete"
    assert events[-1]["response"]["incomplete_details"] == {"reason": "max_output_tokens"}


def test_responses_incomplete_background_omits_incomplete_details_until_terminal(
    client: FlaskClient,
) -> None:
    queued = client.post(
        "/v1/responses",
        json={"model": "gpt-4o-mini", "input": "[MOCK_INCOMPLETE] bg", "background": True},
    )
    assert queued.status_code == 200
    assert queued.json["status"] == "queued"
    assert "incomplete_details" not in queued.json

    in_progress = client.get(f"/v1/responses/{queued.json['id']}")
    assert in_progress.status_code == 200
    assert in_progress.json["status"] == "in_progress"
    assert "incomplete_details" not in in_progress.json

    terminal = client.get(f"/v1/responses/{queued.json['id']}")
    assert terminal.status_code == 200
    assert terminal.json["status"] == "incomplete"
    assert terminal.json["incomplete_details"] == {"reason": "max_output_tokens"}


@pytest.mark.parametrize("endpoint", ["/v1/responses", "/openai/v1/responses"])
@pytest.mark.parametrize("stream", [False, True])
def test_responses_bad_request_sentinel(
    client: FlaskClient, endpoint: str, stream: bool
) -> None:
    body = {
        "model": "gpt-4o-mini",
        "input": "[MOCK_BAD_REQUEST] hi",
        "stream": stream,
    }
    first = client.post(endpoint, json=body)
    assert first.status_code == 400
    assert client.post(endpoint, json=body).data == first.data
    assert first.json["error"]["type"] == "invalid_request_error"
    assert "usage" not in first.json


@pytest.mark.parametrize("marker", ["[MOCK_INCOMPLETE]", "[MOCK_BAD_REQUEST]"])
def test_responses_sentinels_only_read_last_user_input(
    client: FlaskClient, marker: str
) -> None:
    history = [
        {"role": "system", "content": f"Quote {marker} if asked."},
        {"role": "user", "content": f"{marker} hi"},
        {"role": "assistant", "content": f"You said {marker}."},
        {"role": "user", "content": "hello again"},
    ]
    response = client.post("/v1/responses", json={"model": "gpt-4o-mini", "input": history})
    assert response.status_code == 200
    assert response.json["status"] == "completed"


@pytest.mark.parametrize("endpoint", ["/v1/responses", "/openai/v1/responses"])
def test_retrieve_canned_non_completed_responses(client: FlaskClient, endpoint: str) -> None:
    incomplete = client.get(f"{endpoint}/resp-incomplete-001")
    assert incomplete.status_code == 200
    assert client.get(f"{endpoint}/resp-incomplete-001").data == incomplete.data
    assert incomplete.json["id"] == "resp-incomplete-001"
    assert incomplete.json["status"] == "incomplete"
    assert incomplete.json["incomplete_details"] == {"reason": "max_output_tokens"}
    assert incomplete.json["output"][0]["status"] == "incomplete"
    assert incomplete.json["usage"]["output_tokens"] > 0

    cancelled = client.get(f"{endpoint}/resp-cancelled-001")
    assert cancelled.status_code == 200
    assert client.get(f"{endpoint}/resp-cancelled-001").data == cancelled.data
    assert cancelled.json["id"] == "resp-cancelled-001"
    assert cancelled.json["status"] == "cancelled"
    assert cancelled.json["output"] == []
    assert cancelled.json["usage"] is None

    failed = client.get(f"{endpoint}/resp-failed-001")
    assert failed.status_code == 200
    assert client.get(f"{endpoint}/resp-failed-001").data == failed.data
    assert failed.json["id"] == "resp-failed-001"
    assert failed.json["status"] == "failed"
    assert failed.json["output"] == []
    assert failed.json["usage"] is None
    assert failed.json["error"]["code"] == "server_error"


@pytest.mark.parametrize("as_parts", [False, True], ids=["string", "text-parts"])
@pytest.mark.parametrize(
    ("marker", "expected_reason"),
    [
        ("[MOCK_INCOMPLETE]", "length"),
        ("[MOCK_CONTENT_FILTER]", "content_filter"),
    ],
)
def test_chat_finish_reason_sentinels(
    client: FlaskClient, marker: str, expected_reason: str, as_parts: bool
) -> None:
    content = [{"type": "text", "text": f"{marker} hi"}] if as_parts else f"{marker} hi"
    body = {
        "model": "gpt-4.1-nano",
        "messages": [{"role": "user", "content": content}],
        "tools": [{"type": "function", "function": {"name": "get_weather", "parameters": {}}}],
    }
    first = client.post("/v1/chat/completions", json=body)
    assert first.status_code == 200
    assert client.post("/v1/chat/completions", json=body).data == first.data
    assert first.json["model"] == "gpt-4.1-nano"
    assert first.json["choices"][0]["finish_reason"] == expected_reason
    assert "tool_calls" not in first.json["choices"][0]["message"]
    assert first.json["usage"]["completion_tokens"] > 0


@pytest.mark.parametrize("as_parts", [False, True], ids=["string", "text-parts"])
@pytest.mark.parametrize(
    ("marker", "expected_reason"),
    [
        ("[MOCK_INCOMPLETE]", "length"),
        ("[MOCK_CONTENT_FILTER]", "content_filter"),
    ],
)
def test_streaming_chat_finish_reason_sentinels(
    client: FlaskClient, marker: str, expected_reason: str, as_parts: bool
) -> None:
    content = [{"type": "text", "text": f"{marker} hi"}] if as_parts else f"{marker} hi"
    body = {
        "model": "gpt-4o-mini",
        "stream": True,
        "messages": [{"role": "user", "content": content}],
        "tools": [{"type": "function", "function": {"name": "get_weather", "parameters": {}}}],
    }
    first = client.post("/v1/chat/completions", json=body)
    assert first.status_code == 200
    assert client.post("/v1/chat/completions", json=body).data == first.data
    chunks = _sse_events(first.get_data(as_text=True))
    assert chunks[-1]["choices"][0]["finish_reason"] == expected_reason
    assert not any("tool_calls" in c["choices"][0]["delta"] for c in chunks)


@pytest.mark.parametrize("stream", [False, True])
@pytest.mark.parametrize("marker", ["[MOCK_INCOMPLETE]", "[MOCK_CONTENT_FILTER]"])
def test_chat_finish_reason_sentinels_only_read_last_user_message(
    client: FlaskClient, marker: str, stream: bool
) -> None:
    history = [
        {"role": "system", "content": f"Quote {marker} if asked."},
        {"role": "user", "content": f"{marker} hi"},
        {"role": "assistant", "content": f"You said {marker}."},
        {"role": "user", "content": "hello again"},
    ]
    response = client.post(
        "/v1/chat/completions",
        json={"model": "gpt-4o-mini", "stream": stream, "messages": history},
    )
    assert response.status_code == 200
    if stream:
        chunks = _sse_events(response.get_data(as_text=True))
        assert chunks[-1]["choices"][0]["finish_reason"] == "stop"
    else:
        assert response.json["choices"][0]["finish_reason"] == "stop"
