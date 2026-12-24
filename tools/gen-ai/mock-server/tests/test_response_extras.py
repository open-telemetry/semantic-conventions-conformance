# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Tests for OpenAI chat response extras, streamed audio, and file uploads."""

import base64
import io
import json

import pytest
from stream_text import join_fragmented_text

from genai_mock_server import app


@pytest.fixture(name="client")
def _client():
    return app.test_client()


def _sse_chunks(response):
    return [
        json.loads(line[len("data: ") :])
        for line in response.get_data(as_text=True).splitlines()
        if line.startswith("data: ") and line != "data: [DONE]"
    ]


def _chat(client, content, **body):
    return client.post(
        "/v1/chat/completions",
        json={"model": "gpt-4o", "messages": [{"role": "user", "content": content}], **body},
    )


USAGE_DETAILS = {
    "prompt_tokens_details": {"cached_tokens": 8, "cache_write_tokens": 3},
    "completion_tokens_details": {"reasoning_tokens": 5},
}


@pytest.mark.parametrize("tools", [None, [{"type": "function", "function": {"name": "get_weather"}}]])
def test_chat_usage_details_marker(client, tools):
    body = {"tools": tools} if tools else {}
    usage = _chat(client, "hi [MOCK_USAGE_DETAILS]", **body).json["usage"]
    assert {key: usage[key] for key in USAGE_DETAILS} == USAGE_DETAILS
    assert usage["completion_tokens_details"]["reasoning_tokens"] <= usage["completion_tokens"]


@pytest.mark.parametrize("tools", [None, [{"type": "function", "function": {"name": "get_weather"}}]])
def test_chat_streaming_usage_details_marker(client, tools):
    body = {"tools": tools} if tools else {}
    usage = _sse_chunks(_chat(client, "hi [MOCK_USAGE_DETAILS]", stream=True, **body))[-1]["usage"]
    assert {key: usage[key] for key in USAGE_DETAILS} == USAGE_DETAILS
    assert usage["completion_tokens_details"]["reasoning_tokens"] <= usage["completion_tokens"]


def test_chat_without_markers_has_no_extras(client):
    response = _chat(client, "hi").json
    assert "prompt_tokens_details" not in response["usage"]
    assert "completion_tokens_details" not in response["usage"]
    message = response["choices"][0]["message"]
    assert "reasoning_content" not in message
    assert "images" not in message


@pytest.mark.parametrize("tools", [None, [{"type": "function", "function": {"name": "get_weather"}}]])
def test_chat_reasoning_content_marker(client, tools):
    body = {"tools": tools} if tools else {}
    message = _chat(client, "hi [MOCK_REASONING_CONTENT]", **body).json["choices"][0]["message"]
    assert message["reasoning_content"] == "The user asked a question; answer it."
    assert bool(message.get("tool_calls")) == bool(tools)


@pytest.mark.parametrize("tools", [None, [{"type": "function", "function": {"name": "get_weather"}}]])
def test_chat_streaming_reasoning_content_marker(client, tools):
    body = {"tools": tools} if tools else {}
    chunks = _sse_chunks(_chat(client, "hi [MOCK_REASONING_CONTENT]", stream=True, **body))
    deltas = [chunk["choices"][0]["delta"] for chunk in chunks]
    reasoning = [delta["reasoning_content"] for delta in deltas if "reasoning_content" in delta]
    assert reasoning == ["The user asked a question; answer it."]
    assert any("tool_calls" in delta for delta in deltas) == bool(tools)


@pytest.mark.parametrize("sentinel", ["[MOCK_EMPTY_COMPLETION]", "[MOCK_INCOMPLETE]", "[MOCK_CONTENT_FILTER]"])
def test_chat_streaming_sentinels_suppress_reasoning_content(client, sentinel):
    chunks = _sse_chunks(_chat(client, f"hi [MOCK_REASONING_CONTENT] {sentinel}", stream=True))
    deltas = [chunk["choices"][0]["delta"] for chunk in chunks]
    assert not any("reasoning_content" in delta for delta in deltas)


@pytest.mark.parametrize(
    "content",
    [
        pytest.param("draw", id="text-input"),
        pytest.param(
            [
                {"type": "text", "text": "draw from audio"},
                {"type": "input_audio", "input_audio": {"data": "AAAA", "format": "wav"}},
            ],
            id="audio-input",
        ),
    ],
)
def test_chat_image_modality_returns_generated_image(client, content):
    message = _chat(client, content, modalities=["text", "image"]).json["choices"][0]["message"]
    url = message["images"][0]["image_url"]["url"]
    header, _, payload = url.partition(",")
    assert header == "data:image/png;base64"
    assert base64.b64decode(payload).startswith(b"\x89PNG\r\n\x1a\n")


@pytest.mark.parametrize(
    ("content", "expected_input_audio_tokens"),
    [
        pytest.param("speak", 0, id="text-input"),
        pytest.param(
            [
                {"type": "text", "text": "reply in audio"},
                {"type": "input_audio", "input_audio": {"data": "AAAA", "format": "wav"}},
            ],
            10,
            id="audio-input",
        ),
    ],
)
def test_chat_streaming_audio_output(client, content, expected_input_audio_tokens):
    chunks = _sse_chunks(
        _chat(
            client,
            content,
            modalities=["text", "audio"],
            audio={"voice": "alloy", "format": "pcm16"},
            stream=True,
        )
    )
    deltas = [chunk["choices"][0]["delta"] for chunk in chunks]
    assert all("content" not in delta for delta in deltas)
    audio = [delta["audio"] for delta in deltas if "audio" in delta]
    assert audio[0]["id"] == "audio-mock-001"
    assert base64.b64decode("".join(part.get("data", "") for part in audio)) == b"mock"
    assert (
        join_fragmented_text([part["transcript"] for part in audio if "transcript" in part])
        == "This is a response from the mock server."
    )
    assert chunks[-1]["choices"][0]["finish_reason"] == "stop"
    assert chunks[-1]["usage"]["prompt_tokens_details"]["audio_tokens"] == expected_input_audio_tokens
    assert chunks[-1]["usage"]["completion_tokens_details"]["audio_tokens"] == 15


def test_openai_files_upload_is_deterministic(client):
    payload = b"\x00\x00\x00\x18ftypmp42"
    first = client.post(
        "/v1/files",
        data={"purpose": "video", "file": (io.BytesIO(payload), "clip.mp4")},
        content_type="multipart/form-data",
    )
    second = client.post(
        "/v1/files",
        data={"purpose": "video", "file": (io.BytesIO(payload), "clip.mp4")},
        content_type="multipart/form-data",
    )
    assert first.status_code == 200
    assert first.data == second.data
    assert first.json == {
        "id": "file-mock-001",
        "object": "file",
        "bytes": len(payload),
        "created_at": 1700000000,
        "filename": "clip.mp4",
        "purpose": "video",
        "status": "processed",
    }
