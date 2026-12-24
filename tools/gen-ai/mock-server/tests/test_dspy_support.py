# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

import json

import pytest
from flask.testing import FlaskClient

from genai_mock_server import app

TOOLS = [
    {
        "type": "function",
        "name": "add",
        "parameters": {
            "type": "object",
            "properties": {"x": {"type": "integer"}, "y": {"type": "integer"}},
            "required": ["x", "y"],
        },
    },
    {
        "type": "function",
        "name": "submit",
        "parameters": {
            "type": "object",
            "properties": {"answer": {"type": "string"}},
            "required": ["answer"],
        },
    },
]


@pytest.fixture
def client() -> FlaskClient:
    return app.test_client()


def test_responses_calls_first_tool_without_tool_choice(client: FlaskClient) -> None:
    body = {"model": "gpt-4o-mini", "input": "What is 2 + 2?", "tools": TOOLS}
    resp = client.post("/v1/responses", json=body)
    second = client.post("/v1/responses", json=body)
    assert resp.status_code == 200
    assert resp.data == second.data
    assert [item["name"] for item in resp.get_json()["output"]] == ["add"]


def test_responses_calls_tool_named_by_tool_choice(client: FlaskClient) -> None:
    body = {
        "model": "gpt-4o-mini",
        "input": "What is 2 + 2?",
        "tools": TOOLS,
        "tool_choice": {"type": "function", "name": "submit"},
    }
    resp = client.post("/v1/responses", json=body)
    second = client.post("/v1/responses", json=body)
    assert resp.status_code == 200
    assert resp.data == second.data
    (call,) = resp.get_json()["output"]
    assert call["type"] == "function_call"
    assert call["name"] == "submit"
    assert set(json.loads(call["arguments"])) == {"answer"}


def test_responses_tool_choice_forces_tool_after_prior_tool_call(client: FlaskClient) -> None:
    body = {
        "model": "gpt-4o-mini",
        "input": [
            {"role": "user", "content": "What is 2 + 2?"},
            {
                "type": "function_call",
                "id": "fc_mock_001",
                "call_id": "call_mock_001",
                "name": "add",
                "arguments": '{"x": 2, "y": 2}',
            },
            {
                "type": "function_call_output",
                "call_id": "call_mock_001",
                "output": "4",
            },
        ],
        "tools": TOOLS,
        "tool_choice": {"type": "function", "name": "submit"},
    }
    resp = client.post("/v1/responses", json=body)
    second = client.post("/v1/responses", json=body)
    assert resp.status_code == 200
    assert resp.data == second.data
    (call,) = resp.get_json()["output"]
    assert call["type"] == "function_call"
    assert call["name"] == "submit"
    assert call["call_id"] == "call_mock_002"


def test_responses_calls_submit_on_react_follow_up_turn(client: FlaskClient) -> None:
    body = {
        "model": "gpt-4o-mini",
        "input": [
            {"role": "user", "content": "What is 2 + 2?"},
            {
                "type": "function_call",
                "id": "fc_mock_001",
                "call_id": "call_mock_001",
                "name": "add",
                "arguments": '{"x": 2, "y": 2}',
            },
            {
                "type": "function_call_output",
                "call_id": "call_mock_001",
                "output": "4",
            },
            {
                "role": "user",
                "content": "[[ ## turn_budget ## ]]\nTurn 2 of 20 (18 more after this one).",
            },
        ],
        "tools": TOOLS,
    }
    resp = client.post("/v1/responses", json=body)
    second = client.post("/v1/responses", json=body)
    assert resp.status_code == 200
    assert resp.data == second.data
    (call,) = resp.get_json()["output"]
    assert call["type"] == "function_call"
    assert call["name"] == "submit"
    assert call["call_id"] == "call_mock_002"


def test_responses_calls_tool_on_second_question_after_submit(client: FlaskClient) -> None:
    body = {
        "model": "gpt-4o-mini",
        "input": [
            {"role": "user", "content": "What is 2 + 2?"},
            {
                "type": "function_call",
                "id": "fc_mock_001",
                "call_id": "call_mock_001",
                "name": "add",
                "arguments": '{"x": 2, "y": 2}',
            },
            {"type": "function_call_output", "call_id": "call_mock_001", "output": "4"},
            {
                "type": "function_call",
                "id": "fc_mock_002",
                "call_id": "call_mock_002",
                "name": "submit",
                "arguments": '{"answer": "4"}',
            },
            {"type": "function_call_output", "call_id": "call_mock_002", "output": "4"},
            {
                "role": "user",
                "content": "What is 3 + 3?\n[[ ## turn_budget ## ]]\nTurn 1 of 20 (19 more after this one).",
            },
        ],
        "tools": TOOLS,
    }
    resp = client.post("/v1/responses", json=body)
    assert resp.status_code == 200
    (call,) = resp.get_json()["output"]
    assert call["type"] == "function_call"
    assert call["name"] == "add"
    assert call["call_id"] == "call_mock_003"


@pytest.mark.parametrize("method", ["GET", "POST"])
def test_colbert_search(client: FlaskClient, method: str) -> None:
    params = {"query": "What is OpenTelemetry?", "k": 2}
    if method == "GET":
        resp = client.get("/colbert/api/search", query_string=params)
        second = client.get("/colbert/api/search", query_string=params)
    else:
        resp = client.post("/colbert/api/search", json=params)
        second = client.post("/colbert/api/search", json=params)
    assert resp.status_code == 200
    assert resp.data == second.data
    expected = [
        {
            "text": "ColBERT result 0 for What is OpenTelemetry?",
            "pid": 100,
            "rank": 1,
            "score": 0.95,
            "prob": 0.5,
            **({"long_text": "ColBERT result 0 for What is OpenTelemetry?"} if method == "POST" else {}),
        },
        {
            "text": "ColBERT result 1 for What is OpenTelemetry?",
            "pid": 101,
            "rank": 2,
            "score": 0.85,
            "prob": 0.25,
            **({"long_text": "ColBERT result 1 for What is OpenTelemetry?"} if method == "POST" else {}),
        },
    ]
    assert resp.get_json()["topk"] == expected


def test_colbert_search_without_query_reports_error(client: FlaskClient) -> None:
    body = client.get("/colbert/api/search").get_json()
    assert body["error"] is True
    assert "topk" not in body
