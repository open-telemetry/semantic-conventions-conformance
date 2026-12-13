# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

import pytest
from aws_event_stream import aws_events
from flask.testing import FlaskClient

from genai_mock_server import app


@pytest.fixture
def client() -> FlaskClient:
    return app.test_client()


@pytest.mark.parametrize("limit,expected", [(1, 1), (2, 2), (5, 2)])
def test_retrieve_returns_ranked_documents(
    client: FlaskClient, limit: int, expected: int
) -> None:
    body = {
        "retrievalQuery": {"text": "What is the capital of France?"},
        "retrievalConfiguration": {
            "vectorSearchConfiguration": {"numberOfResults": limit}
        },
    }
    response = client.post("/knowledgebases/KB12345678/retrieve", json=body)
    assert response.status_code == 200
    assert (
        response.data
        == client.post("/knowledgebases/KB12345678/retrieve", json=body).data
    )
    results = response.json["retrievalResults"]
    assert len(results) == expected
    assert results[0]["content"] == {
        "type": "TEXT",
        "text": "Paris is the capital of France.",
    }
    assert results[0]["location"] == {
        "type": "S3",
        "s3Location": {"uri": "s3://KB12345678/document-1.txt"},
    }
    assert all(isinstance(result["score"], float) for result in results)
    assert [result["score"] for result in results] == sorted(
        [result["score"] for result in results], reverse=True
    )


def test_retrieve_defaults_to_two_results(client: FlaskClient) -> None:
    response = client.post(
        "/knowledgebases/KB12345678/retrieve",
        json={"retrievalQuery": {"text": "hi"}},
    )
    assert len(response.json["retrievalResults"]) == 2


@pytest.mark.parametrize("session_id", [None, "existing-session"])
def test_retrieve_and_generate_preserves_the_session(
    client: FlaskClient, session_id: str | None
) -> None:
    body = {"input": {"text": "What is the capital of France?"}}
    if session_id is not None:
        body["sessionId"] = session_id
    response = client.post("/retrieveAndGenerate", json=body)
    assert response.status_code == 200
    assert response.json == {
        "output": {"text": "Paris is the capital of France."},
        "sessionId": session_id or "mock-session-001",
    }
    assert response.data == client.post("/retrieveAndGenerate", json=body).data


@pytest.mark.parametrize("session_id", [None, "existing-session"])
def test_retrieve_and_generate_stream_uses_output_events(
    client: FlaskClient, session_id: str | None
) -> None:
    body = {"input": {"text": "What is the capital of France?"}}
    if session_id is not None:
        body["sessionId"] = session_id
    response = client.post("/retrieveAndGenerateStream", json=body)
    assert response.status_code == 200
    assert response.headers["x-amzn-bedrock-knowledge-base-session-id"] == (
        session_id or "mock-session-001"
    )
    assert (
        response.data
        == client.post("/retrieveAndGenerateStream", json=body).data
    )
    events = aws_events(response)
    assert all(event_type == "output" for event_type, _ in events)
    pieces = [chunk["text"] for _, chunk in events]
    assert sum(bool(piece) for piece in pieces) > 1
    assert "".join(pieces) == (
        "Paris is the capital of France."
    )
