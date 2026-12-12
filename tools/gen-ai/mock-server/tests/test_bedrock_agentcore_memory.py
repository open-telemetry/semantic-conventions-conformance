# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

import re

import pytest

from genai_mock_server import app, bedrock_agentcore


_MISSING_RECORD_ID = "mem-missing-" + "0" * 28
_RECORD_TIMESTAMP = 1735689600


@pytest.fixture
def client():
    return app.test_client()


def _reset_memory_store(monkeypatch):
    monkeypatch.setattr(bedrock_agentcore, "_MEMORIES", {})
    monkeypatch.setattr(bedrock_agentcore, "_RECORDS", {})
    monkeypatch.setattr(bedrock_agentcore, "_RECORD_COUNTER", 0)


def _create_memory(client, name, *, expiry=30):
    response = client.post("/memories/create", json={"name": name, "eventExpiryDuration": expiry})
    assert response.status_code == 201
    return response


@pytest.fixture
def memory(client, monkeypatch):
    _reset_memory_store(monkeypatch)
    return _create_memory(client, "test_memory").json["memory"]["id"]


def _create_record_input(text, index=0, *, namespace="/"):
    return {
        "requestIdentifier": f"request-{index}",
        "namespaces": [namespace],
        "content": {"text": text},
        "timestamp": _RECORD_TIMESTAMP,
    }


def _update_record_input(record_id, **fields):
    return {"memoryRecordId": record_id, "timestamp": _RECORD_TIMESTAMP, **fields}


def _retrieve_request(namespace="/", **criteria):
    return {"namespace": namespace, "searchCriteria": {"searchQuery": "test query", **criteria}}


def _retrieve_records(client, memory_id, body):
    path = f"/memories/{memory_id}/retrieve"
    response = client.post(path, json=body)
    assert response.status_code == 200
    assert client.post(path, json=body).data == response.data
    return response.json


def test_memory_creation_reports_expiry(client, monkeypatch):
    _reset_memory_store(monkeypatch)
    memory = _create_memory(client, "test_memory", expiry=7).json["memory"]
    assert re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]{0,99}-[a-zA-Z0-9]{10}", memory["id"])
    assert memory["arn"].endswith(f":memory/{memory['id']}")
    assert memory["name"] == "test_memory"
    assert memory["status"] == "ACTIVE"
    assert memory["eventExpiryDuration"] == 7


def test_memory_record_lifecycle(client, memory):
    path = f"/memories/{memory}"
    namespace = "/test"
    assert _retrieve_records(client, memory, _retrieve_request(namespace)) == {
        "memoryRecordSummaries": []
    }
    records = [
        _create_record_input(f"record-{index}", index, namespace=namespace)
        for index in range(3)
    ]
    created = client.post(f"{path}/memoryRecords/batchCreate", json={"records": records})
    assert created.status_code == 201
    assert created.json["failedRecords"] == []
    successful = created.json["successfulRecords"]
    ids = [record["memoryRecordId"] for record in successful]
    assert len(set(ids)) == 3
    assert all(re.fullmatch(r"mem-[a-zA-Z0-9_-]{36,46}", record_id) for record_id in ids)
    assert [record["requestIdentifier"] for record in successful] == [
        record["requestIdentifier"] for record in records
    ]
    assert all(record["status"] == "SUCCEEDED" for record in successful)

    updated = client.post(
        f"{path}/memoryRecords/batchUpdate",
        json={"records": [
            _update_record_input(ids[1], content={"text": "updated"}),
            _update_record_input(ids[2]),
            _update_record_input(_MISSING_RECORD_ID, content={"text": "missing"}),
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
    retrieved = _retrieve_records(
        client, memory, _retrieve_request(namespace, memoryStrategyId="strategy-test", topK=3)
    )
    expected_contents = [{"text": "record-0"}, {"text": "updated"}, {"text": "record-2"}]
    assert retrieved == {"memoryRecordSummaries": [
        {
            "memoryRecordId": record_id,
            "content": content,
            "memoryStrategyId": "strategy-test",
            "namespaces": [namespace],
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
        client, memory, _retrieve_request(namespace, topK=3)
    )["memoryRecordSummaries"]
    assert [record["memoryRecordId"] for record in remaining] == [ids[0], ids[2]]
    assert all(record["namespaces"] == [namespace] for record in remaining)
    assert all(record["memoryStrategyId"] == "" for record in remaining)
    deleted_memory = client.delete(f"{path}/delete")
    assert deleted_memory.status_code == 200
    assert deleted_memory.json == {"memoryId": memory, "status": "DELETING"}
    assert client.post(f"{path}/retrieve", json=_retrieve_request(namespace)).status_code == 404

    replacement_id = _create_memory(client, "replacement").json["memory"]["id"]
    assert _retrieve_records(client, replacement_id, _retrieve_request(namespace)) == {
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
        json={"records": [_create_record_input(str(i), i) for i in range(6)]},
    )
    assert created.status_code == 201
    ids = [record["memoryRecordId"] for record in created.json["successfulRecords"]]
    assert len(ids) == len(set(ids)) == 6
    retrieved = _retrieve_records(client, memory, _retrieve_request(**criteria))
    assert [
        record["memoryRecordId"] for record in retrieved["memoryRecordSummaries"]
    ] == ids[-count:]


def test_memory_sequence_replays_identically(client, monkeypatch):
    sequences = []
    for _ in range(2):
        _reset_memory_store(monkeypatch)
        created = _create_memory(client, "replay")
        path = f"/memories/{created.json['memory']['id']}"
        records = client.post(
            f"{path}/memoryRecords/batchCreate",
            json={"records": [_create_record_input("original")]},
        )
        assert records.status_code == 201
        record_id = records.json["successfulRecords"][0]["memoryRecordId"]
        responses = [created, records]
        responses.append(client.post(
            f"{path}/memoryRecords/batchUpdate",
            json={"records": [_update_record_input(record_id, content={"text": "updated"})]},
        ))
        responses.append(client.post(f"{path}/retrieve", json=_retrieve_request()))
        responses.append(client.delete(f"{path}/memoryRecords/{record_id}"))
        responses.append(client.delete(f"{path}/delete"))
        assert all(response.status_code == 200 for response in responses[2:])
        sequences.append([response.data for response in responses])
    assert sequences[0] == sequences[1]


@pytest.mark.parametrize("method,operation,body", [
    ("delete", "delete", None),
    ("post", "memoryRecords/batchCreate", {"records": [_create_record_input("missing")]}),
    ("post", "memoryRecords/batchUpdate", {
        "records": [_update_record_input(_MISSING_RECORD_ID, content={"text": "missing"})],
    }),
    ("post", "retrieve", _retrieve_request()),
    ("delete", f"memoryRecords/{_MISSING_RECORD_ID}", None),
])
def test_memory_operations_reject_missing_memory(client, memory, method, operation, body):
    deleted = client.delete(f"/memories/{memory}/delete")
    assert deleted.status_code == 200
    response = client.open(f"/memories/{memory}/{operation}", method=method.upper(), json=body)
    assert response.status_code == 404
    assert response.json == {"message": f"Memory {memory} not found"}
