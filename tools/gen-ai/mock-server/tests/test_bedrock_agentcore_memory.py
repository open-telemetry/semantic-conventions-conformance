# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

import pytest

from genai_mock_server import app, bedrock_agentcore


_MISSING_RECORD_ID = "missing-record-" + "0" * 25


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


def _retrieve_records(client, memory_id, body):
    path = f"/memories/{memory_id}/retrieve"
    response = client.post(path, json=body)
    assert response.status_code == 200
    assert client.post(path, json=body).data == response.data
    return response.json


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
    assert _retrieve_records(client, memory, {}) == {"memoryRecordSummaries": []}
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
            {"memoryRecordId": _MISSING_RECORD_ID, "content": {"text": "missing"}},
        ]},
    )
    assert updated.status_code == 200
    assert updated.json == {
        "successfulRecords": [
            {"memoryRecordId": ids[1], "status": "SUCCEEDED"},
            {"memoryRecordId": ids[2], "status": "SUCCEEDED"},
        ],
        "failedRecords": [{
            "memoryRecordId": _MISSING_RECORD_ID,
            "status": "FAILED",
            "errorCode": 404,
            "errorMessage": f"Memory record {_MISSING_RECORD_ID} not found",
        }],
    }
    retrieved = _retrieve_records(client, memory, {
        "namespace": "/test",
        "searchCriteria": {"memoryStrategyId": "strategy-test", "topK": 3},
    })
    expected_contents = [{"text": "record-0"}, {"text": "updated"}, {"text": "record-2"}]
    assert retrieved == {"memoryRecordSummaries": [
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
    remaining = _retrieve_records(
        client, memory, {"searchCriteria": {"topK": 3}}
    )["memoryRecordSummaries"]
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
    assert _retrieve_records(client, replacement_id, {}) == {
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
    retrieved = _retrieve_records(client, memory, {"searchCriteria": criteria})
    assert [
        record["memoryRecordId"] for record in retrieved["memoryRecordSummaries"]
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
    ("delete", f"memoryRecords/{_MISSING_RECORD_ID}"),
])
def test_memory_operations_reject_missing_memory(client, memory, method, operation):
    deleted = client.delete(f"/memories/{memory}/delete")
    assert deleted.status_code == 200
    response = client.open(f"/memories/{memory}/{operation}", method=method.upper(), json={})
    assert response.status_code == 404
    assert response.json == {"message": f"Memory {memory} not found"}
