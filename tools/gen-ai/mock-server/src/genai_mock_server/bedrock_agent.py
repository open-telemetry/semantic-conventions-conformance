"""AWS Bedrock Agent control-plane and Agent Runtime-compatible endpoints.

Serves both the ``bedrock-agent`` (control plane) and ``bedrock-agent-runtime``
(data plane) operations against a single mock URL, since both boto3 clients
accept the same ``endpoint_url``.
"""

import base64
import json

from flask import Blueprint, Response, request

from ._common import encode_aws_event_stream_message

bp = Blueprint("bedrock_agent", __name__)

_AGENT_COUNTER = 0


# Control plane -------------------------------------------------------------


@bp.route("/agents/", methods=["PUT"])
def bedrock_agent_create():
    """Handle Bedrock Agent CreateAgent."""
    global _AGENT_COUNTER
    _AGENT_COUNTER += 1
    body = request.get_json(silent=True) or {}
    agent_id = f"MOCKAGENTID{_AGENT_COUNTER:03d}"
    agent = {
        "agentId": agent_id,
        "agentName": body.get("agentName", "unnamed-agent"),
        "agentArn": f"arn:aws:bedrock:us-east-1:123456789012:agent/{agent_id}",
        "agentVersion": "DRAFT",
        "agentStatus": "CREATING",
        "foundationModel": body.get("foundationModel"),
        "instruction": body.get("instruction"),
        "description": body.get("description"),
        "idleSessionTTLInSeconds": body.get("idleSessionTTLInSeconds", 600),
        "agentResourceRoleArn": body.get(
            "agentResourceRoleArn", "arn:aws:iam::123456789012:role/service-role/AmazonBedrockExecutionRoleForAgents"
        ),
        "createdAt": "2026-04-08T00:00:00Z",
        "updatedAt": "2026-04-08T00:00:00Z",
    }
    return Response(
        json.dumps({"agent": {k: v for k, v in agent.items() if v is not None}}),
        status=202,
        mimetype="application/json",
    )


# Data plane ----------------------------------------------------------------


_AGENT_FOUNDATION_MODEL = "anthropic.claude-3-5-haiku-20241022-v1:0"


def _stream_invoke(
    agent_id,
    alias_id,
    session_id,
    *,
    input_text="",
    foundation_model=_AGENT_FOUNDATION_MODEL,
    enable_trace=False,
    stream_final_response=False,
):
    """Yield Bedrock Agent invoke_agent event-stream chunks in binary format."""
    parts = ("This is a response ", "from the mock server.")
    events = []
    if enable_trace:
        # Each trace event carries one orchestration step, and the service sends
        # them all before the final answer. Token usage is reported only here.
        steps = (
            {
                "modelInvocationInput": {
                    "traceId": "trace-mock-001",
                    "type": "ORCHESTRATION",
                    "foundationModel": foundation_model,
                    "text": json.dumps({"messages": [{"role": "user", "content": input_text}]}),
                }
            },
            {
                "modelInvocationOutput": {
                    "traceId": "trace-mock-001",
                    "rawResponse": {"content": "".join(parts)},
                    "metadata": {"usage": {"inputTokens": 25, "outputTokens": 10}},
                }
            },
            {
                "observation": {
                    "traceId": "trace-mock-001",
                    "type": "FINISH",
                    "finalResponse": {"text": "".join(parts)},
                }
            },
        )
        for step in steps:
            trace_payload = {
                "sessionId": session_id,
                "eventTime": "2026-04-08T00:00:00Z",
                "trace": {"orchestrationTrace": step},
            }
            if agent_id is not None:
                trace_payload["agentId"] = agent_id
                trace_payload["agentAliasId"] = alias_id
                trace_payload["agentVersion"] = "1"
            events.append(("trace", trace_payload))
    if not stream_final_response:
        parts = ("".join(parts),)
    events.extend(
        ("chunk", {"bytes": base64.b64encode(text.encode("utf-8")).decode("ascii")})
        for text in parts
    )
    for event_type, body in events:
        payload = json.dumps(body).encode("utf-8")
        yield encode_aws_event_stream_message(event_type, payload)


@bp.route("/agents/<agent_id>/agentAliases/<alias_id>/sessions/<session_id>/text", methods=["POST"])
def bedrock_agent_invoke(agent_id, alias_id, session_id):
    """Handle Bedrock Agent Runtime InvokeAgent."""
    body = request.get_json(silent=True) or {}
    streaming = body.get("streamingConfigurations") or {}
    return Response(
        _stream_invoke(
            agent_id,
            alias_id,
            session_id,
            input_text=body.get("inputText", ""),
            enable_trace=bool(body.get("enableTrace")),
            stream_final_response=bool(streaming.get("streamFinalResponse")),
        ),
        mimetype="application/vnd.amazon.eventstream",
        headers={
            "x-amzn-bedrock-agent-session-id": session_id,
            "x-amz-bedrock-agent-content-type": "application/json",
        },
    )


@bp.route("/agents/<session_id>", methods=["POST"])
def bedrock_inline_agent_invoke(session_id):
    """Handle Bedrock Agent Runtime InvokeInlineAgent."""
    body = request.get_json(silent=True) or {}
    streaming = body.get("streamingConfigurations") or {}
    return Response(
        _stream_invoke(
            None,
            None,
            session_id,
            input_text=body.get("inputText", ""),
            foundation_model=body.get("foundationModel") or _AGENT_FOUNDATION_MODEL,
            enable_trace=bool(body.get("enableTrace")),
            stream_final_response=bool(streaming.get("streamFinalResponse")),
        ),
        mimetype="application/vnd.amazon.eventstream",
        headers={
            "x-amz-bedrock-agent-session-id": session_id,
            "x-amzn-bedrock-agent-content-type": "application/json",
        },
    )


@bp.route("/knowledgebases/<knowledge_base_id>/retrieve", methods=["POST"])
def bedrock_retrieve(knowledge_base_id: str) -> dict[str, object]:
    body = request.get_json(silent=True) or {}
    configuration = (body.get("retrievalConfiguration") or {}).get("vectorSearchConfiguration") or {}
    limit = configuration.get("numberOfResults", 2)
    documents = [
        ("Paris is the capital of France.", 0.87),
        ("France is in Western Europe.", 0.61),
    ]
    return {
        "retrievalResults": [
            {
                "content": {"type": "TEXT", "text": text},
                "location": {
                    "type": "S3",
                    "s3Location": {"uri": f"s3://{knowledge_base_id}/document-{index}.txt"},
                },
                "score": score,
            }
            for index, (text, score) in enumerate(documents[:limit], start=1)
        ]
    }


def _knowledge_base_id(body: dict[str, object]) -> str:
    config = body.get("retrieveAndGenerateConfiguration") or {}
    kb_config = config.get("knowledgeBaseConfiguration") or {} if isinstance(config, dict) else {}
    return (kb_config.get("knowledgeBaseId") if isinstance(kb_config, dict) else None) or "KB12345678"


def _knowledge_base_citation(kb_id: str, text: str) -> dict[str, object]:
    return {
        "generatedResponsePart": {
            "textResponsePart": {
                "span": {"start": 0, "end": len(text)},
                "text": text,
            }
        },
        "retrievedReferences": [
            {
                "content": {"type": "TEXT", "text": text},
                "location": {
                    "type": "S3",
                    "s3Location": {"uri": f"s3://{kb_id}/document-1.txt"},
                },
            }
        ],
    }


@bp.route("/retrieveAndGenerate", methods=["POST"])
def bedrock_retrieve_and_generate() -> dict[str, object]:
    body = request.get_json(silent=True) or {}
    text = "Paris is the capital of France."
    return {
        "output": {"text": text},
        "citations": [_knowledge_base_citation(_knowledge_base_id(body), text)],
        "sessionId": body.get("sessionId", "mock-session-001"),
    }


@bp.route("/retrieveAndGenerateStream", methods=["POST"])
def bedrock_retrieve_and_generate_stream() -> Response:
    body = request.get_json(silent=True) or {}
    text = "Paris is the capital of France."
    events = [
        ("output", {"text": "Paris is the capital "}),
        ("output", {"text": "of France."}),
        ("citation", _knowledge_base_citation(_knowledge_base_id(body), text)),
    ]
    chunks = (
        encode_aws_event_stream_message(event_type, json.dumps(payload).encode("utf-8"))
        for event_type, payload in events
    )
    return Response(
        chunks,
        mimetype="application/vnd.amazon.eventstream",
        headers={
            "x-amzn-bedrock-knowledge-base-session-id": body.get("sessionId", "mock-session-001"),
        },
    )
