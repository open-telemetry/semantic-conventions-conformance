# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

import json

import pytest
from flask.testing import FlaskClient
from stream_text import join_fragmented_text
from tool_call_stream import streamed_tool_calls

from genai_mock_server import app, assistants

_TOOL = {
    "type": "function",
    "function": {
        "name": "get_weather",
        "parameters": {
            "type": "object",
            "properties": {"city": {"type": "string"}},
        },
    },
}


@pytest.fixture
def client() -> FlaskClient:
    client = app.test_client()
    client.environ_base["HTTP_OPENAI_BETA"] = "assistants=v2"
    return client


@pytest.fixture
def assistant_with_tool(monkeypatch: pytest.MonkeyPatch) -> str:
    # The create route returns the same ID the run routes use as a fallback.
    assistant_id = "asst_tool_test"
    monkeypatch.setitem(assistants._assistants, assistant_id, {"tools": [_TOOL]})
    return assistant_id


def _events(response) -> list[tuple[str, object]]:
    assert response.mimetype == "text/event-stream"
    body = response.get_data(as_text=True)
    assert body.endswith("event: done\ndata: [DONE]\n\n")
    events = []
    for block in body.strip().split("\n\n")[:-1]:
        event_line, data_line = block.split("\n")
        assert event_line.startswith("event: ")
        assert data_line.startswith("data: ")
        events.append(
            (event_line[len("event: ") :], json.loads(data_line[len("data: ") :]))
        )
    return events


def _assert_streamed_answer(events) -> None:
    created, in_progress, *deltas, completed = [
        event for event in events if event[0].startswith("thread.message.")
    ]
    assert [created[0], in_progress[0], completed[0]] == [
        "thread.message.created",
        "thread.message.in_progress",
        "thread.message.completed",
    ]
    message = completed[1]
    assert created[1]["id"] == in_progress[1]["id"] == message["id"]
    pieces = []
    for name, data in deltas:
        assert name == "thread.message.delta"
        assert data["id"] == message["id"]
        contents = data["delta"]["content"]
        for content in contents:
            assert content["type"] == "text"
            assert content["index"] == 0
        pieces.append("".join(content["text"]["value"] for content in contents))
    expected = "This is a response from the mock server."
    assert join_fragmented_text(pieces) == expected
    [content] = message["content"]
    assert content["type"] == "text"
    assert content["text"]["value"] == expected
    assert message["status"] == "completed"


def test_streamed_run_stops_at_requires_action_when_tools_are_offered(
    client: FlaskClient, assistant_with_tool: str
) -> None:
    body = {"assistant_id": assistant_with_tool}
    plain = client.post("/v1/threads/thread-mock-001/runs", json=body).json
    assert plain["assistant_id"] == assistant_with_tool
    assert plain["status"] == "requires_action"

    events = _events(
        client.post(
            "/v1/threads/thread-mock-001/runs", json={**body, "stream": True}
        )
    )

    assert [name for name, _ in events[:5]] == [
        "thread.run.created",
        "thread.run.queued",
        "thread.run.in_progress",
        "thread.run.step.created",
        "thread.run.step.in_progress",
    ]
    step_id = events[3][1]["id"]
    for _, step in events[3:5]:
        assert step["id"] == step_id
        assert step["step_details"]["tool_calls"] == []

    batches = []
    for name, data in events[5:-1]:
        assert name == "thread.run.step.delta"
        assert data["id"] == step_id
        details = data["delta"]["step_details"]
        assert details["type"] == "tool_calls"
        batches.append(details["tool_calls"])
    calls = streamed_tool_calls(batches, require_argument_continuation=True)
    expected = plain["required_action"]["submit_tool_outputs"]["tool_calls"]
    assert calls == dict(enumerate(expected))
    assert json.loads(calls[0]["function"]["arguments"]) == {"city": "mock-city"}
    assert events[-1] == ("thread.run.requires_action", {**plain, "usage": None})


def test_streamed_tool_outputs_complete_the_run(
    client: FlaskClient, assistant_with_tool: str
) -> None:
    run = client.post(
        "/v1/threads/thread-mock-001/runs",
        json={"assistant_id": assistant_with_tool, "stream": True},
    )
    run_id = _events(run)[-1][1]["id"]

    events = _events(
        client.post(
            f"/v1/threads/thread-mock-001/runs/{run_id}/submit_tool_outputs",
            json={
                "tool_outputs": [
                    {"tool_call_id": "call_mock_001", "output": "sunny"}
                ],
                "stream": True,
            },
        )
    )

    names = [name for name, _ in events]
    assert names[:3] == [
        "thread.run.queued",
        "thread.run.in_progress",
        "thread.run.step.completed",
    ]
    tool_step = events[2][1]
    assert tool_step["id"] == "step-mock-001"
    assert tool_step["status"] == "completed"
    [tool_call] = tool_step["step_details"]["tool_calls"]
    assert tool_call["id"] == "call_mock_001"
    assert tool_call["function"]["output"] == "sunny"
    assert names[-1] == "thread.run.completed"
    _assert_streamed_answer(events)
    completed = events[-1][1]
    assert completed["status"] == "completed"
    assert completed["usage"]["total_tokens"] == 37
    retrieved = client.get(f"/v1/threads/thread-mock-001/runs/{run_id}").json
    assert retrieved == completed


@pytest.mark.parametrize(
    "stream_option", [{}, {"stream": False}], ids=["default", "explicit-false"]
)
def test_non_streaming_tool_outputs_complete_the_run(
    client: FlaskClient, monkeypatch: pytest.MonkeyPatch, stream_option: dict
) -> None:
    # Seed a non-default ID so returning the create route's fixed ID fails.
    run_id = "run_tool_output_test"
    thread_id = "thread_tool_output_test"
    assistant_id = "asst_tool_output_test"
    tool_call = {
        "id": "call_tool_output_test",
        "type": "function",
        "function": {"name": "get_weather", "arguments": '{"city":"Seattle"}'},
    }
    monkeypatch.setitem(
        assistants._runs,
        run_id,
        {
            "id": run_id,
            "object": "thread.run",
            "thread_id": thread_id,
            "assistant_id": assistant_id,
            "status": "requires_action",
            "required_action": {
                "type": "submit_tool_outputs",
                "submit_tool_outputs": {"tool_calls": [tool_call]},
            },
        },
    )
    tool_outputs = [{"tool_call_id": tool_call["id"], "output": "overcast"}]
    url = f"/v1/threads/{thread_id}/runs/{run_id}"

    submitted = client.post(
        f"{url}/submit_tool_outputs",
        json={"tool_outputs": tool_outputs, **stream_option},
    )

    for response in (submitted, client.get(url)):
        assert response.status_code == 200
        assert response.mimetype == "application/json"
        completed = response.json
        assert completed["object"] == "thread.run"
        assert completed["status"] == "completed"
        assert completed["id"] == run_id
        assert completed["thread_id"] == thread_id
        assert completed["assistant_id"] == assistant_id
        assert completed.get("required_action") is None
        assert completed["usage"]["total_tokens"] == 37


def test_streamed_run_without_tools_answers_in_one_stream(
    client: FlaskClient,
) -> None:
    events = _events(
        client.post(
            "/v1/threads/thread-mock-001/runs",
            json={"assistant_id": "asst-unknown", "stream": True},
        )
    )

    names = [name for name, _ in events]
    assert names[0] == "thread.run.created"
    assert "thread.run.requires_action" not in names
    assert names[-1] == "thread.run.completed"
    _assert_streamed_answer(events)
    assert events[-1][1]["status"] == "completed"
    assert events[-1][1]["usage"] == {
        "prompt_tokens": 25,
        "completion_tokens": 12,
        "total_tokens": 37,
    }


def test_create_thread_returns_the_standalone_response(client: FlaskClient) -> None:
    response = client.post("/v1/threads", json={})

    assert response.status_code == 200
    assert response.mimetype == "application/json"
    thread = response.json
    assert thread["object"] == "thread"
    assert isinstance(thread["id"], str) and thread["id"]
    assert isinstance(thread["created_at"], int)
    assert thread["metadata"] == {}
    assert client.post("/v1/threads", json={}).data == response.data


def test_streamed_create_thread_and_run_starts_with_the_thread(
    client: FlaskClient,
) -> None:
    events = _events(
        client.post(
            "/v1/threads/runs",
            json={"assistant_id": "asst-mock-001", "stream": True},
        )
    )

    assert events[0][0] == "thread.created"
    assert events[0][1]["id"] == "thread-mock-001"
    assert events[-1][0] == "thread.run.completed"


def test_streamed_create_thread_and_run_with_tools_requires_action(
    client: FlaskClient, assistant_with_tool: str
) -> None:
    events = _events(
        client.post(
            "/v1/threads/runs",
            json={"assistant_id": assistant_with_tool, "stream": True},
        )
    )

    assert events[0][0] == "thread.created"
    assert events[-1][0] == "thread.run.requires_action"
    assert events[-1][1]["assistant_id"] == assistant_with_tool
    run_id = events[-1][1]["id"]

    events = _events(
        client.post(
            f"/v1/threads/thread-mock-001/runs/{run_id}/submit_tool_outputs",
            json={
                "tool_outputs": [
                    {"tool_call_id": "call_mock_001", "output": "sunny"}
                ],
                "stream": True,
            },
        )
    )
    assert events[-1][0] == "thread.run.completed"


def test_create_thread_and_run_without_stream_requires_action_with_tools(
    client: FlaskClient, assistant_with_tool: str
) -> None:
    run = client.post(
        "/v1/threads/runs", json={"assistant_id": assistant_with_tool}
    ).json

    assert run["status"] == "requires_action"
    assert run["assistant_id"] == assistant_with_tool
    [tool_call] = run["required_action"]["submit_tool_outputs"]["tool_calls"]
    assert tool_call["function"]["name"] == "get_weather"


def test_repeated_streamed_tool_output_submission_is_identical(
    client: FlaskClient, assistant_with_tool: str
) -> None:
    run = client.post(
        "/v1/threads/thread-mock-001/runs",
        json={"assistant_id": assistant_with_tool, "stream": True},
    )
    run_id = _events(run)[-1][1]["id"]
    url = f"/v1/threads/thread-mock-001/runs/{run_id}/submit_tool_outputs"
    body = {
        "tool_outputs": [{"tool_call_id": "call_mock_001", "output": "sunny"}],
        "stream": True,
    }

    first = client.post(url, json=body).get_data()
    second = client.post(url, json=body).get_data()

    assert b"thread.run.step.completed" in first
    assert first == second


def test_assistant_message_creation_and_listing(client):
    path = "/v1/threads/thread-test/messages"
    body = {"role": "assistant", "content": "hello"}
    response = client.post(path, json=body)
    assert response.status_code == 200
    assert client.post(path, json=body).data == response.data
    assert response.json == {
        "id": "msg-mock-001", "object": "thread.message",
        "created_at": 1700000000, "thread_id": "thread-test", "role": "assistant",
        "content": [{"type": "text", "text": {"value": "hello", "annotations": []}}],
        "metadata": {},
    }
    listed = client.get(path)
    assert listed.status_code == 200
    assert client.get(path).data == listed.data
    assert listed.json == {
        "object": "list",
        "data": [{
            "id": "msg-mock-002", "object": "thread.message",
            "created_at": 1700000001, "thread_id": "thread-test", "role": "assistant",
            "content": [{"type": "text", "text": {
                "value": "This is a response from the mock server.", "annotations": [],
            }}],
            "metadata": {},
        }],
        "first_id": "msg-mock-002", "last_id": "msg-mock-002", "has_more": False,
    }


def test_assistant_run_is_listed_and_deletion_removes_tools(client, monkeypatch):
    monkeypatch.setattr(assistants, "_assistants", {})
    monkeypatch.setattr(assistants, "_runs", {})
    monkeypatch.setattr(assistants, "_run_tool_calls", {})
    tools = [{"type": "function", "function": {"name": "get_weather"}}]
    configuration = {
        "name": "Weather assistant",
        "description": "Answers weather questions.",
        "model": "gpt-4o",
        "instructions": "Use get_weather to answer weather questions.",
        "metadata": {"purpose": "weather"},
    }
    created = client.post(
        "/v1/assistants", json={**configuration, "tools": tools}
    )
    assert created.status_code == 200
    assistant = created.json
    assert assistant["object"] == "assistant"
    for field, value in configuration.items():
        assert assistant[field] == value
    assert assistant["tools"] == tools

    path = "/v1/threads/thread-with-assistant/runs"
    body = {"assistant_id": assistant["id"]}
    started = client.post(path, json=body)
    assert started.status_code == 200
    run = started.json
    assert run["status"] == "requires_action"

    # Creating another run would reuse the fixed run ID.
    other_run = {**run, "id": "run-other-thread", "thread_id": "thread-other"}
    assistants._runs[other_run["id"]] = other_run
    listed = client.get(path)
    assert listed.status_code == 200
    assert listed.json["data"] == [run]

    deleted = client.delete(f"/v1/assistants/{assistant['id']}")
    assert deleted.status_code == 200
    assert deleted.json == {
        "id": assistant["id"], "object": "assistant.deleted", "deleted": True,
    }
    next_run = client.post(path, json=body)
    assert next_run.status_code == 200
    assert next_run.json["status"] == "completed"
    assert "required_action" not in next_run.json


def test_assistant_unknown_run_returns_canned_completion(client):
    path = "/v1/threads/thread-test/runs/run-unknown-test"
    response = client.get(path)
    assert response.status_code == 200
    assert client.get(path).data == response.data
    assert response.json == {
        "id": "run-unknown-test", "object": "thread.run",
        "created_at": 1700000000, "thread_id": "thread-test",
        "assistant_id": "asst-mock-001", "status": "completed", "model": "gpt-4o-mini",
        "usage": {"prompt_tokens": 25, "completion_tokens": 12, "total_tokens": 37},
        "metadata": {},
    }
