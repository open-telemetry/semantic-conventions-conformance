# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Regression coverage for provider operations and specialized responses."""

import base64
import json
import struct
import zlib

import pytest

from genai_mock_server import (
    app,
    assistants,
    bedrock_agent,
    bedrock_agentcore,
    openai,
)


@pytest.fixture
def client():
    return app.test_client()


def _reset_memory_store(monkeypatch):
    monkeypatch.setattr(bedrock_agentcore, "_MEMORIES", {})
    monkeypatch.setattr(bedrock_agentcore, "_RECORDS", {})
    monkeypatch.setattr(bedrock_agentcore, "_RECORD_COUNTER", 0)


@pytest.fixture
def memory(client, monkeypatch):
    _reset_memory_store(monkeypatch)
    response = client.post("/memories/create", json={"name": "test-memory"})
    assert response.status_code == 201
    return response.json["memory"]["id"]


def _post(client, path, body):
    response = client.post(path, json=body)
    assert response.status_code == 200
    assert client.post(path, json=body).data == response.data
    return response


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


def _aws_events(response):
    assert response.mimetype == "application/vnd.amazon.eventstream"
    data = response.data
    events = []
    offset = 0
    while offset < len(data):
        total, header_length, prelude_crc = struct.unpack_from("!III", data, offset)
        assert total >= 16 + header_length
        assert offset + total <= len(data)
        frame = data[offset : offset + total]
        assert zlib.crc32(frame[:8]) == prelude_crc
        assert zlib.crc32(frame[:-4]) == struct.unpack("!I", frame[-4:])[0]
        headers = {}
        position = 12
        while position < 12 + header_length:
            name_length = frame[position]
            position += 1
            name = frame[position : position + name_length].decode()
            position += name_length
            assert frame[position] == 7
            value_length = struct.unpack_from("!H", frame, position + 1)[0]
            position += 3
            headers[name] = frame[position : position + value_length].decode()
            position += value_length
        assert position == 12 + header_length
        assert headers[":message-type"] == "event"
        assert headers[":content-type"] == "application/json"
        events.append(
            (headers[":event-type"], json.loads(frame[position:-4]))
        )
        offset += total
    assert offset == len(data)
    return events


@pytest.mark.parametrize(
    "fields,expected_expiry",
    [({}, 30), ({"eventExpiryDuration": 7}, 7)],
    ids=["default", "explicit"],
)
def test_memory_creation_reports_expiry(client, monkeypatch, fields, expected_expiry):
    _reset_memory_store(monkeypatch)
    response = client.post("/memories/create", json={"name": "test-memory", **fields})
    assert response.status_code == 201
    memory = response.json["memory"]
    assert memory["id"]
    assert memory["arn"].endswith(f":memory/{memory['id']}")
    assert memory["name"] == "test-memory"
    assert memory["status"] == "ACTIVE"
    assert memory["eventExpiryDuration"] == expected_expiry


def test_memory_record_lifecycle(client, memory):
    path = f"/memories/{memory}"
    assert _post(client, f"{path}/retrieve", {}).json == {
        "memoryRecordSummaries": []
    }
    records = [
        {"requestIdentifier": f"request-{index}", "content": {"text": f"record-{index}"}}
        for index in range(3)
    ]
    created = client.post(f"{path}/memoryRecords/batchCreate", json={"records": records})
    assert created.status_code == 201
    assert created.json["failedRecords"] == []
    successful = created.json["successfulRecords"]
    ids = [record["memoryRecordId"] for record in successful]
    assert len(set(ids)) == 3
    assert all(len(record_id) >= 40 for record_id in ids)
    assert [record["requestIdentifier"] for record in successful] == [
        record["requestIdentifier"] for record in records
    ]
    assert all(record["status"] == "SUCCEEDED" for record in successful)

    updated = client.post(
        f"{path}/memoryRecords/batchUpdate",
        json={"records": [
            {"memoryRecordId": ids[1], "content": {"text": "updated"}},
            {"memoryRecordId": ids[2]},
            {"memoryRecordId": "missing-record", "content": {"text": "missing"}},
        ]},
    )
    assert updated.status_code == 200
    assert updated.json == {
        "successfulRecords": [
            {"memoryRecordId": ids[1], "status": "SUCCEEDED"},
            {"memoryRecordId": ids[2], "status": "SUCCEEDED"},
        ],
        "failedRecords": [{
            "memoryRecordId": "missing-record",
            "status": "FAILED",
            "errorCode": 404,
            "errorMessage": "Memory record missing-record not found",
        }],
    }
    retrieved = _post(client, f"{path}/retrieve", {
        "namespace": "/test",
        "searchCriteria": {"memoryStrategyId": "strategy-test", "topK": 3},
    })
    expected_contents = [{"text": "record-0"}, {"text": "updated"}, {"text": "record-2"}]
    assert retrieved.json == {"memoryRecordSummaries": [
        {
            "memoryRecordId": record_id,
            "content": content,
            "memoryStrategyId": "strategy-test",
            "namespaces": ["/test"],
            "createdAt": 1735689600.0,
            "score": 0.93,
            "metadata": {"author": {"stringValue": "assistant"}},
        }
        for record_id, content in zip(ids, expected_contents, strict=True)
    ]}

    deleted = client.delete(f"{path}/memoryRecords/{ids[1]}")
    assert deleted.status_code == 200
    assert deleted.json == {"memoryRecordId": ids[1]}
    missing = client.delete(f"{path}/memoryRecords/{ids[1]}")
    assert missing.status_code == 404
    assert missing.json == {"message": f"Memory record {ids[1]} not found"}
    remaining = _post(
        client, f"{path}/retrieve", {"searchCriteria": {"topK": 3}}
    ).json["memoryRecordSummaries"]
    assert [record["memoryRecordId"] for record in remaining] == [ids[0], ids[2]]
    assert all(record["namespaces"] == ["/"] for record in remaining)
    assert all(record["memoryStrategyId"] == "" for record in remaining)
    deleted_memory = client.delete(f"{path}/delete")
    assert deleted_memory.status_code == 200
    assert deleted_memory.json == {"memoryId": memory, "status": "DELETING"}
    assert client.post(f"{path}/retrieve", json={}).status_code == 404

    replacement = client.post("/memories/create", json={"name": "replacement"})
    assert replacement.status_code == 201
    replacement_id = replacement.json["memory"]["id"]
    assert _post(client, f"/memories/{replacement_id}/retrieve", {}).json == {
        "memoryRecordSummaries": []
    }


@pytest.mark.parametrize(
    "criteria,count",
    [({}, 5), ({"topK": 2}, 2), ({"topK": 10}, 6)],
    ids=["default", "explicit", "above-record-count"],
)
def test_memory_retrieves_the_most_recent_records(client, memory, criteria, count):
    path = f"/memories/{memory}"
    created = client.post(
        f"{path}/memoryRecords/batchCreate",
        json={"records": [{"content": {"text": str(i)}} for i in range(6)]},
    )
    assert created.status_code == 201
    ids = [record["memoryRecordId"] for record in created.json["successfulRecords"]]
    assert len(ids) == len(set(ids)) == 6
    retrieved = _post(client, f"{path}/retrieve", {"searchCriteria": criteria})
    assert [
        record["memoryRecordId"] for record in retrieved.json["memoryRecordSummaries"]
    ] == ids[-count:]


def test_memory_sequence_replays_identically(client, monkeypatch):
    sequences = []
    for _ in range(2):
        _reset_memory_store(monkeypatch)
        created = client.post("/memories/create", json={"name": "replay"})
        assert created.status_code == 201
        path = f"/memories/{created.json['memory']['id']}"
        records = client.post(
            f"{path}/memoryRecords/batchCreate",
            json={"records": [{"content": {"text": "original"}}]},
        )
        assert records.status_code == 201
        record_id = records.json["successfulRecords"][0]["memoryRecordId"]
        responses = [created, records]
        responses.append(client.post(
            f"{path}/memoryRecords/batchUpdate",
            json={"records": [{"memoryRecordId": record_id, "content": {"text": "updated"}}]},
        ))
        responses.append(client.post(f"{path}/retrieve", json={}))
        responses.append(client.delete(f"{path}/memoryRecords/{record_id}"))
        responses.append(client.delete(f"{path}/delete"))
        assert all(response.status_code == 200 for response in responses[2:])
        sequences.append([response.data for response in responses])
    assert sequences[0] == sequences[1]


@pytest.mark.parametrize("method,operation", [
    ("delete", "delete"),
    ("post", "memoryRecords/batchCreate"),
    ("post", "memoryRecords/batchUpdate"),
    ("post", "retrieve"),
    ("delete", "memoryRecords/missing-record"),
])
def test_memory_operations_reject_missing_memory(client, memory, method, operation):
    deleted = client.delete(f"/memories/{memory}/delete")
    assert deleted.status_code == 200
    response = client.open(f"/memories/{memory}/{operation}", method=method.upper(), json={})
    assert response.status_code == 404
    assert response.json == {"message": f"Memory {memory} not found"}


def test_bedrock_agent_creation_reports_model_and_status(client, monkeypatch):
    monkeypatch.setattr(bedrock_agent, "_AGENT_COUNTER", 0)
    response = client.put(
        "/agents/", json={"agentName": "test-agent", "foundationModel": "test-model"}
    )
    assert response.status_code == 202
    agent = response.json["agent"]
    assert agent["agentId"]
    assert agent["agentArn"].endswith(f":agent/{agent['agentId']}")
    assert agent["agentName"] == "test-agent"
    assert agent["foundationModel"] == "test-model"
    assert agent["agentStatus"] == "CREATING"
    assert agent["agentVersion"] == "DRAFT"


@pytest.mark.parametrize("enable_trace", [False, True])
def test_bedrock_agent_invocation_events(client, enable_trace):
    path = "/agents/agent-test/agentAliases/alias-test/sessions/session-test/text"
    response = _post(client, path, {"inputText": "hi", "enableTrace": enable_trace})
    assert response.headers["x-amzn-bedrock-agent-session-id"] == "session-test"
    assert response.headers["x-amz-bedrock-agent-content-type"] == "application/json"
    events = _aws_events(response)
    assert [name for name, _ in events] == (["chunk", "trace"] if enable_trace else ["chunk"])
    assert base64.b64decode(events[0][1]["bytes"]) == b"This is a response from the mock server."
    if enable_trace:
        assert events[1][1] == {
            "agentId": "agent-test",
            "agentAliasId": "alias-test",
            "agentVersion": "1",
            "sessionId": "session-test",
            "eventTime": "2026-04-08T00:00:00Z",
            "trace": {"customOrchestrationTrace": {
                "traceId": "trace-mock-001",
                "event": {"text": "Mock orchestration trace"},
            }},
        }


def test_bedrock_converse_stream_events(client):
    response = _post(client, "/model/amazon.titan-text-express-v1/converse-stream", {
        "messages": [{"role": "user", "content": [{"text": "hi"}]}],
    })
    start, *deltas, block_stop, stop, metadata = _aws_events(response)
    assert start == ("messageStart", {"role": "assistant"})
    assert len(deltas) > 1
    assert all(
        name == "contentBlockDelta" and event["contentBlockIndex"] == 0
        for name, event in deltas
    )
    assert "".join(event["delta"]["text"] for _, event in deltas) == "This is a mock streamed response."
    assert block_stop == ("contentBlockStop", {"contentBlockIndex": 0})
    assert stop == ("messageStop", {"stopReason": "end_turn"})
    assert metadata == ("metadata", {
        "usage": {"inputTokens": 25, "outputTokens": 6, "totalTokens": 31},
        "metrics": {"latencyMs": 100},
    })


def test_azure_agent_version_creation_and_deletion(client):
    body = {
        "definition": {"kind": "prompt", "model": "test-model"},
        "description": "test description",
        "metadata": {"purpose": "test"},
    }
    response = _post(client, "/agents/test-agent/versions", body)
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


def test_assistant_message_creation_and_listing(client):
    path = "/v1/threads/thread-test/messages"
    response = _post(client, path, {"role": "assistant", "content": "hello"})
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
    assert started.json["status"] == "requires_action"
    listed = client.get(path)
    assert listed.status_code == 200
    assert listed.json["data"] == [started.json]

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


def test_cohere_v1_chat_response(client):
    response = _post(client, "/v1/chat", {"model": "command-r", "message": "hi"})
    assert response.json == {
        "text": "This is a response from the mock server.",
        "generation_id": "cohere-mock-001", "finish_reason": "COMPLETE",
        "meta": {
            "tokens": {"input_tokens": 25, "output_tokens": 12},
            "billed_units": {"input_tokens": 25, "output_tokens": 12},
        },
    }


def test_cohere_v1_embeddings_response(client):
    response = _post(client, "/v1/embed", {
        "model": "embed-v4.0", "texts": ["hi", "there"], "output_dimension": 4,
    })
    assert response.json == {
        "response_type": "embeddings_floats", "id": "cohere-embed-mock-001",
        "embeddings": [[0.001] * 4, [0.001] * 4], "texts": ["hi", "there"],
        "meta": {"api_version": {"version": "1"}, "billed_units": {"input_tokens": 16}},
    }


def test_google_single_embedding_response(client):
    response = _post(client, "/v1beta/models/text-embedding-004:embedContent", {
        "content": {"parts": [{"text": "hi"}]},
    })
    assert response.json == {
        "embedding": {"values": [0.001] * 256},
        "usageMetadata": {"promptTokenCount": 8},
    }


@pytest.mark.parametrize("body,expected", [
    ({}, {"name": "agents/mock-agent-123", "displayName": "test-agent"}),
    ({"name": "custom-agent", "display_name": "Custom"},
     {"name": "agents/custom-agent", "displayName": "Custom"}),
])
def test_google_agent_creation(client, body, expected):
    assert _post(client, "/v1beta/agents", body).json == expected


@pytest.mark.parametrize("instances", [[], [{"content": "hi"}], [{"content": "hi"}, {"content": "there"}]])
def test_vertex_predict_embeddings(client, instances):
    response = _post(client,
        "/v1/projects/test/locations/us-central1/publishers/google/models/text-embedding-004:predict",
        {"instances": instances},
    )
    assert response.json == {
        "predictions": [{"embeddings": {"values": [0.001] * 256}} for _ in instances],
        "metadata": {"billableCharacterCount": 13},
    }


def test_anthropic_text_stream_events(client):
    response = _post(client, "/v1/messages", {
        "model": "test-claude", "stream": True,
        "messages": [{"role": "user", "content": "hi"}],
    })
    events = []
    for block in _sse_blocks(response):
        name, data = block.split("\n")
        event = json.loads(_sse_value(data, "data"))
        assert _sse_value(name, "event") == event["type"]
        events.append(event)

    start, block_start, *deltas, block_stop, end, stop = events
    assert start["type"] == "message_start"
    message = start["message"]
    assert message["id"]
    assert message["type"] == "message"
    assert message["model"] == "test-claude"
    assert message["role"] == "assistant"
    assert message["content"] == []
    assert message["stop_reason"] is None
    assert message["usage"] == {"input_tokens": 25, "output_tokens": 0}
    assert block_start == {
        "type": "content_block_start", "index": 0,
        "content_block": {"type": "text", "text": ""},
    }
    assert len(deltas) > 1
    for event in deltas:
        assert event["type"] == "content_block_delta"
        assert event["index"] == 0
        assert event["delta"]["type"] == "text_delta"
    assert "".join(event["delta"]["text"] for event in deltas) == "This is a mock streamed response."
    assert block_stop == {"type": "content_block_stop", "index": 0}
    assert end == {
        "type": "message_delta", "delta": {"stop_reason": "end_turn", "stop_sequence": None},
        "usage": {"output_tokens": 6},
    }
    assert stop == {"type": "message_stop"}


def test_anthropic_compaction_response(client):
    response = _post(client, "/v1/messages", {
        "model": "test-claude", "messages": [{"role": "user", "content": "compact"}],
        "context_management": {"edits": [{"type": "compact_20260112"}]},
    })
    assert response.json["model"] == "test-claude"
    assert response.json["stop_reason"] == "compaction"
    assert response.json["content"] == [{
        "type": "compaction", "encrypted_content": "opaque encrypted compaction state",
    }]
    assert response.json["usage"] == {
        "input_tokens": 25, "output_tokens": 8,
        "iterations": [{
            "type": "compaction", "input_tokens": 80, "output_tokens": 8,
            "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0,
        }],
    }


@pytest.mark.parametrize("prompt,count", [
    ("Format your final answer according to the following OpenAPI schema", 1),
    ("Task Execution Planner", 1),
    ("Task Execution Planner: Task Number 1 - first; Task Number 2 - second", 2),
])
def test_openai_planner_responses(client, prompt, count):
    response = _post(client, "/v1/chat/completions", {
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
    response = _post(client, "/v1/chat/completions", {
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
    response = _post(client, "/v1/chat/completions", {
        "messages": [{"role": "system", "content": prompt}],
        "response_format": {"type": "json_object"},
    })
    assert json.loads(response.json["choices"][0]["message"]["content"]) == {
        "explanation": explanation, "score": 5,
    }


def test_openai_planner_retry_responses(client):
    body = {
        "model": "test-model",
        "messages": [{"role": "system", "content": "Task Execution Planner [FORCE_PLANNER_MULTI_CALL]"}],
    }
    refused = _post(client, "/v1/chat/completions", {
        **body, "response_format": {"type": "json_schema"},
    }).json
    assert refused["model"] == "test-model"
    assert refused["choices"][0]["finish_reason"] == "stop"
    assert refused["choices"][0]["message"]["refusal"] == "I am unable to produce structured output for that request."
    assert refused["choices"][0]["message"]["content"] is None
    invalid = _post(client, "/v1/chat/completions", body).json
    assert invalid["model"] == "test-model"
    assert invalid["choices"][0]["message"]["content"] == "I drafted this plan but it is not in the requested schema."
    with pytest.raises(json.JSONDecodeError):
        json.loads(invalid["choices"][0]["message"]["content"])
    converted = _post(client, "/v1/chat/completions", {
        "messages": [{
            "role": "system",
            "content": "Format your final answer according to the following OpenAPI schema",
        }],
    }).json
    plans = json.loads(converted["choices"][0]["message"]["content"])
    assert plans["list_of_plans_per_task"][0]["task_number"] == 1


def test_openai_compaction_output_is_stored(client, monkeypatch):
    monkeypatch.setattr(openai, "_STORED_RESPONSES", {})
    body = {
        "model": "test-model", "input": "compact",
        "context_management": [{"type": "compaction"}],
    }
    response = _post(client, "/v1/responses", body)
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


@pytest.mark.parametrize("provider,path,model", [
    ("mistral", "/mistral/v1/chat/completions", "mistral-small-latest"),
    ("ollama", "/api/chat", "llama3.2"),
])
def test_tool_call_stream_matches_non_streaming_response(client, provider, path, model):
    body = {
        "model": model, "messages": [{"role": "user", "content": "weather?"}],
        "tools": [{"type": "function", "function": {
            "name": "get_weather", "parameters": {
                "type": "object", "properties": {"location": {"type": "string"}},
                "required": ["location"],
            },
        }}],
    }
    complete = _post(client, path, {**body, "stream": False}).json
    streamed = _post(client, path, {**body, "stream": True})
    if provider == "mistral":
        *blocks, terminal = _sse_blocks(streamed)
        assert _sse_value(terminal, "data") == "[DONE]"
        events = [json.loads(_sse_value(block, "data")) for block in blocks]
        assert len(events) == 3
        assert all(event["model"] == model for event in events)
        assert events[0]["choices"][0]["delta"] == {"role": "assistant", "content": ""}
        calls = events[1]["choices"][0]["delta"]["tool_calls"]
        assert calls == complete["choices"][0]["message"]["tool_calls"]
        assert calls[0]["id"] == "callmock1"
        assert calls[0]["function"]["name"] == "get_weather"
        assert json.loads(calls[0]["function"]["arguments"]) == {"location": "Seattle"}
        assert events[-1]["choices"][0]["finish_reason"] == "tool_calls"
        assert events[-1]["usage"] == {"prompt_tokens": 50, "completion_tokens": 20, "total_tokens": 70}
    else:
        assert streamed.mimetype == "application/x-ndjson"
        events = [json.loads(line) for line in streamed.get_data(as_text=True).splitlines()]
        assert len(events) == 2
        assert events[0]["done"] is False
        assert events[0]["model"] == model
        assert events[0]["message"] == complete["message"]
        assert events[0]["message"]["tool_calls"] == [{
            "function": {"name": "get_weather", "arguments": {"location": "Seattle"}},
        }]
        assert events[-1] == {**complete, "message": {"role": "assistant", "content": ""}}
        assert events[-1]["done"] is True
        assert events[-1]["prompt_eval_count"] == 50
        assert events[-1]["eval_count"] == 20
