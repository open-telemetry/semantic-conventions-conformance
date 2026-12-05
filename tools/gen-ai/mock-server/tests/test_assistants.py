# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

import json

import pytest
from flask.testing import FlaskClient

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
    return app.test_client()


@pytest.fixture
def assistant_with_tool(client: FlaskClient):
    assistant = client.post(
        "/v1/assistants", json={"model": "gpt-4o-mini", "tools": [_TOOL]}
    ).json
    yield assistant["id"]
    client.delete(f"/v1/assistants/{assistant['id']}")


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


def test_streamed_run_stops_at_requires_action_when_tools_are_offered(
    client: FlaskClient, assistant_with_tool: str
) -> None:
    body = {"assistant_id": assistant_with_tool}
    plain = client.post("/v1/threads/thread-mock-001/runs", json=body).json

    events = _events(
        client.post(
            "/v1/threads/thread-mock-001/runs", json={**body, "stream": True}
        )
    )

    assert [name for name, _ in events] == [
        "thread.run.created",
        "thread.run.queued",
        "thread.run.in_progress",
        "thread.run.step.created",
        "thread.run.step.in_progress",
        "thread.run.step.delta",
        "thread.run.step.delta",
        "thread.run.requires_action",
    ]
    assert events[3][1]["step_details"]["tool_calls"] == []
    [tool_call] = plain["required_action"]["submit_tool_outputs"]["tool_calls"]
    header, arguments = (
        data["delta"]["step_details"]["tool_calls"][0] for _, data in events[5:7]
    )
    assert header["index"] == arguments["index"] == 0
    assert header["id"] == tool_call["id"]
    assert header["function"]["name"] == tool_call["function"]["name"]
    assert (
        header["function"]["arguments"] + arguments["function"]["arguments"]
        == tool_call["function"]["arguments"]
    )
    assert events[-1][1] == {**plain, "usage": None}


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
    text = "".join(
        data["delta"]["content"][0]["text"]["value"]
        for name, data in events
        if name == "thread.message.delta"
    )
    message = next(d for n, d in events if n == "thread.message.completed")
    assert message["content"][0]["text"]["value"] == text
    completed = events[-1][1]
    assert completed["status"] == "completed"
    assert completed["usage"]["total_tokens"] == 37
    retrieved = client.get(f"/v1/threads/thread-mock-001/runs/{run_id}").json
    assert retrieved == completed


def test_plain_tool_outputs_complete_and_persist_the_run(
    client: FlaskClient, assistant_with_tool: str, monkeypatch
) -> None:
    monkeypatch.setattr(assistants, "_runs", {})
    monkeypatch.setattr(assistants, "_run_tool_calls", {})
    path = "/v1/threads/thread-plain-submission/runs"
    body = {"assistant_id": assistant_with_tool, "model": "gpt-4.1-mini"}
    started = client.post(path, json=body)
    assert started.status_code == 200
    run = started.json
    assert run["status"] == "requires_action"
    assert run["model"] == body["model"]
    (call,) = run["required_action"]["submit_tool_outputs"]["tool_calls"]
    outputs = [{"tool_call_id": call["id"], "output": "sunny"}]
    url = f"{path}/{run['id']}"

    response = client.post(
        f"{url}/submit_tool_outputs", json={"tool_outputs": outputs}
    )
    assert response.status_code == 200
    assert response.mimetype == "application/json"
    completed = response.json
    assert completed == {
        **{key: value for key, value in run.items() if key != "required_action"},
        "status": "completed", "tool_outputs": outputs,
    }
    assert completed["usage"] == {
        "prompt_tokens": 25, "completion_tokens": 12, "total_tokens": 37,
    }
    retrieved = client.get(url)
    assert retrieved.status_code == 200
    assert retrieved.json == completed


def test_run_accepts_agent_id_in_place_of_assistant_id(client, monkeypatch) -> None:
    # The fixture ID would match the server's fallback even if agent_id were ignored.
    agent_id = "asst-agent-test"
    monkeypatch.setattr(assistants, "_assistants", {agent_id: {"tools": [_TOOL]}})
    monkeypatch.setattr(assistants, "_runs", {})
    monkeypatch.setattr(assistants, "_run_tool_calls", {})
    response = client.post("/v1/threads/thread-agent/runs", json={"agent_id": agent_id})
    assert response.status_code == 200
    run = response.json
    assert run["assistant_id"] == agent_id
    assert run["status"] == "requires_action"
    (call,) = run["required_action"]["submit_tool_outputs"]["tool_calls"]
    assert call["function"]["name"] == "get_weather"


def _assistant_lifecycle(client, monkeypatch, prefix):
    monkeypatch.setattr(assistants, "_assistants", {})
    monkeypatch.setattr(assistants, "_runs", {})
    monkeypatch.setattr(assistants, "_run_tool_calls", {})
    bodies = {}

    def request(method, path, body=None):
        response = client.open(f"{prefix}{path}", method=method, json=body)
        assert response.status_code == 200, f"{method} {prefix}{path}: {response.data!r}"
        bodies[method, path] = response.data
        return response.json

    assistant_id = request("POST", "/assistants", {"tools": [_TOOL]})["id"]
    thread_id = request("POST", "/threads")["id"]
    thread = f"/threads/{thread_id}"
    request("POST", f"{thread}/messages", {"content": "hi"})
    request("GET", f"{thread}/messages")
    run_body = {"assistant_id": assistant_id}
    run = request("POST", f"{thread}/runs", run_body)
    assert run["status"] == "requires_action"
    (call,) = run["required_action"]["submit_tool_outputs"]["tool_calls"]
    run_path = f"{thread}/runs/{run['id']}"
    completed = request("POST", f"{run_path}/submit_tool_outputs", {
        "tool_outputs": [{"tool_call_id": call["id"], "output": "sunny"}],
    })
    assert completed["status"] == "completed"
    assert request("GET", run_path) == completed
    assert request("GET", f"{thread}/runs")["data"] == [completed]
    assert request("POST", "/threads/runs", run_body)["status"] == "requires_action"
    request("DELETE", f"/assistants/{assistant_id}")
    return bodies


@pytest.mark.parametrize("prefix", ["/openai", ""], ids=["openai", "bare"])
def test_assistant_route_aliases_match_the_v1_routes(client, monkeypatch, prefix):
    expected = _assistant_lifecycle(client, monkeypatch, "/v1")
    assert _assistant_lifecycle(client, monkeypatch, prefix) == expected


def test_empty_run_list_returns_a_completed_run_and_pagination(client, monkeypatch):
    monkeypatch.setattr(assistants, "_runs", {})
    path = "/v1/threads/thread-empty-list/runs"
    response = client.get(path)
    assert response.status_code == 200
    assert response.json == {
        "object": "list",
        "data": [{
            "id": "run-mock-001", "object": "thread.run",
            "created_at": 1700000000, "thread_id": "thread-empty-list",
            "assistant_id": "asst-mock-001", "status": "completed",
            "model": "gpt-4o-mini", "instructions": None, "tools": [],
            "usage": {"prompt_tokens": 25, "completion_tokens": 12, "total_tokens": 37},
            "metadata": {},
        }],
        "first_id": "run-mock-001", "last_id": "run-mock-001", "has_more": False,
    }
    assert client.get(path).data == response.data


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
    assert "thread.message.completed" in names
    assert names[-1] == "thread.run.completed"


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
    created = client.post("/v1/assistants", json={"tools": tools})
    assert created.status_code == 200
    assistant = created.json
    assert assistant["object"] == "assistant"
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
