"""OpenAI-compatible chat / embeddings / responses endpoints."""

import copy
import hashlib
import json
import re
from threading import Lock

from flask import Blueprint, Response, request

from ._common import (
    mock_json_schema_value,
    mock_tool_arguments,
    next_tool_call_index,
    offered_tool,
    should_call_tool,
    sse,
)

bp = Blueprint("openai", __name__)

# Store the response and its polling or streaming state together.
_RESPONSE_LOCK = Lock()

# `POST /v1/responses` stores by default. Background streams are always stored
# so clients can resume them.
_STORED_RESPONSES = {}

# IDs of stored background streams, which may be resumed via
# `GET /v1/responses/{id}?stream=true&starting_after=...`.
_RESUMABLE_RESPONSES = set()

# IDs of non-streaming background responses awaiting their first GET.
_RUNNING_RESPONSES = set()
_QUEUED_RESPONSE_COUNTS: dict[str, int] = {}


CHAT_REFUSAL_RESPONSE = {
    "id": "chatcmpl-mock-refusal-001",
    "object": "chat.completion",
    "service_tier": "default",
    "created": 1700000000,
    "model": "gpt-4o-mini",
    "choices": [
        {
            "index": 0,
            "message": {
                "role": "assistant",
                "content": None,
                "refusal": "I am unable to produce structured output for that request.",
            },
            "finish_reason": "stop",
        }
    ],
    "usage": {
        "prompt_tokens": 30,
        "completion_tokens": 18,
        "total_tokens": 48,
    },
}


CHAT_RESPONSE = {
    "id": "chatcmpl-mock-001",
    "object": "chat.completion",
    "service_tier": "default",
    "created": 1700000000,
    "model": "gpt-4o-mini",
    "choices": [
        {
            "index": 0,
            "message": {
                "role": "assistant",
                "content": "This is a response from the mock server.",
            },
            "finish_reason": "stop",
        }
    ],
    "usage": {
        "prompt_tokens": 25,
        "completion_tokens": 12,
        "total_tokens": 37,
    },
}

# A completion the provider ends without output: usage reports an explicit 0,
# which instrumentation has to record rather than treat as missing.
CHAT_EMPTY_COMPLETION_RESPONSE = {
    "id": "chatcmpl-mock-empty-001",
    "object": "chat.completion",
    "service_tier": "default",
    "created": 1700000000,
    "model": "gpt-4o-mini",
    "choices": [
        {
            "index": 0,
            "message": {"role": "assistant", "content": ""},
            "finish_reason": "stop",
        }
    ],
    "usage": {
        "prompt_tokens": 25,
        "completion_tokens": 0,
        "total_tokens": 25,
    },
}

# A rejected request: no completion and no usage, so the operation fails
# without any token count from the provider.
CHAT_BAD_REQUEST_ERROR = {
    "error": {
        "message": "The mock server rejected this request.",
        "type": "invalid_request_error",
        "param": None,
        "code": "mock_rejected",
    }
}


CHAT_TOOL_CALL_RESPONSE = {
    "id": "chatcmpl-mock-002",
    "object": "chat.completion",
    "service_tier": "default",
    "created": 1700000000,
    "model": "gpt-4o-mini",
    "choices": [
        {
            "index": 0,
            "message": {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "id": "call_mock_001",
                        "type": "function",
                        "function": {
                            "name": "get_weather",
                            "arguments": '{"location": "Seattle"}',
                        },
                    }
                ],
            },
            "finish_reason": "tool_calls",
        }
    ],
    "usage": {
        "prompt_tokens": 50,
        "completion_tokens": 20,
        "total_tokens": 70,
    },
}

CHAT_AUDIO_RESPONSE = {
    "id": "chatcmpl-mock-audio-001",
    "object": "chat.completion",
    "service_tier": "default",
    "created": 1700000000,
    "model": "gpt-4o-audio-preview",
    "choices": [
        {
            "index": 0,
            "message": {
                "role": "assistant",
                "content": "This is a response from the mock server.",
            },
            "finish_reason": "stop",
        }
    ],
    "usage": {
        "prompt_tokens": 40,
        # OpenAI breaks out audio (and cached) tokens within the prompt total.
        "prompt_tokens_details": {"audio_tokens": 0, "cached_tokens": 0},
        "completion_tokens": 20,
        "completion_tokens_details": {"audio_tokens": 0, "reasoning_tokens": 0},
        "total_tokens": 60,
    },
}

CHAT_AUDIO_MESSAGE_PART = {
    "id": "audio-mock-001",
    "expires_at": 1700003600,
    "data": "bW9jaw==",
    "transcript": "This is a response from the mock server.",
}

EMBEDDING_RESPONSE = {
    "id": "embd-mock-001",
    "object": "list",
    "data": [
        {
            "object": "embedding",
            "index": 0,
            "embedding": [0.001] * 256,
        }
    ],
    "model": "text-embedding-3-small",
    "usage": {
        "prompt_tokens": 8,
        "total_tokens": 8,
    },
}

RESPONSES_RESPONSE = {
    "id": "resp-mock-001",
    "object": "response",
    "created_at": 1700000000,
    "status": "completed",
    "service_tier": "default",
    "model": "gpt-4o-mini",
    "output": [
        {
            "type": "message",
            "id": "msg-mock-001",
            "role": "assistant",
            "status": "completed",
            "content": [
                {
                    "type": "output_text",
                    "text": "This is a response from the mock server.",
                    "annotations": [],
                }
            ],
        }
    ],
    "usage": {
        "input_tokens": 25,
        "input_tokens_details": {
            "cached_tokens": 5,
            "cache_write_tokens": 8,
            "cache_write_tokens_details": {
                "ttl_30m_tokens": 5,
                "ttl_12h_tokens": 3,
            },
        },
        "output_tokens": 12,
        "output_tokens_details": {
            "reasoning_tokens": 3,
        },
        "total_tokens": 37,
    },
    "tools": [],
}


RESPONSES_INCOMPLETE_RESPONSE = {
    "id": "resp-incomplete-001",
    "object": "response",
    "created_at": 1700000000,
    "status": "incomplete",
    "incomplete_details": {"reason": "max_output_tokens"},
    "service_tier": "default",
    "model": "gpt-4o-mini",
    "output": [
        {
            "type": "message",
            "id": "msg-mock-incomplete-001",
            "role": "assistant",
            "status": "incomplete",
            "content": [
                {
                    "type": "output_text",
                    "text": "This is a partial response from the mock server.",
                    "annotations": [],
                }
            ],
        }
    ],
    "usage": {
        "input_tokens": 25,
        "input_tokens_details": {
            "cached_tokens": 5,
            "cache_write_tokens": 8,
            "cache_write_tokens_details": {
                "ttl_30m_tokens": 5,
                "ttl_12h_tokens": 3,
            },
        },
        "output_tokens": 12,
        "output_tokens_details": {
            "reasoning_tokens": 3,
        },
        "total_tokens": 37,
    },
    "tools": [],
}


def _served_service_tier(body):
    """The tier the request is answered on.

    The real API reports the tier that actually served the request, so "auto"
    comes back as the tier it resolved to rather than as "auto".
    """
    requested = body.get("service_tier")
    if not requested or requested == "auto":
        return "default"
    return requested


def _has_audio_input(body):
    for message in body.get("messages") or []:
        content = message.get("content")
        if isinstance(content, list):
            for part in content:
                if isinstance(part, dict) and part.get("type") == "input_audio":
                    return True
    return False


def _wants_audio_output(body):
    return "audio" in (body.get("modalities") or [])


def _chat_audio_response(body):
    """Report audio tokens on the side of the exchange that actually carries audio."""
    response = copy.deepcopy(CHAT_AUDIO_RESPONSE)
    usage = response["usage"]
    if _has_audio_input(body):
        usage["prompt_tokens_details"]["audio_tokens"] = 10
    if _wants_audio_output(body):
        usage["completion_tokens_details"]["audio_tokens"] = 15
        message = response["choices"][0]["message"]
        message["audio"] = copy.deepcopy(CHAT_AUDIO_MESSAGE_PART)
        message["content"] = None
    return response


def _responses_current_turn(request_input):
    """Input items since the last user message."""
    last_user = -1
    for index, item in enumerate(request_input):
        if item.get("role") == "user":
            last_user = index
    return request_input[last_user + 1 :]


def _extract_text_content(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(
            part.get("text", "")
            for part in content
            if isinstance(part, dict) and isinstance(part.get("text"), str)
        )
    return ""


def _last_user_text(body):
    """Text content of the last user message, where the chat sentinels are read."""
    for message in reversed(body.get("messages", [])):
        if message.get("role") == "user":
            return _extract_text_content(message.get("content"))
    return ""


def _chat_sentinel_finish_reason(user_text):
    if "[MOCK_INCOMPLETE]" in user_text:
        return "length"
    if "[MOCK_CONTENT_FILTER]" in user_text:
        return "content_filter"
    return None


def _responses_last_user_text(body):
    """Text of the last user input item, where Responses sentinels are read."""
    raw_input = body.get("input")
    if isinstance(raw_input, str):
        return raw_input
    if isinstance(raw_input, list):
        for item in reversed(raw_input):
            if not isinstance(item, dict) or item.get("role") != "user":
                continue
            return _extract_text_content(item.get("content"))
    return ""


def _responses_called_tool_info(items):
    """Tool names called, and every call id seen, in Responses input shape."""
    called_names = set()
    call_ids = []
    for item in items:
        if item.get("type") == "function_call":
            name = item.get("name")
            if name:
                called_names.add(name)
        if item.get("type") in ("function_call", "function_call_output"):
            call_id = item.get("call_id")
            if call_id:
                call_ids.append(call_id)
    return called_names, call_ids


def _responses_forced_tool(body):
    """The tool ``tool_choice`` forces, or ``None`` when none is forced."""
    tools = body.get("tools") or []
    tool_choice = body.get("tool_choice")
    if isinstance(tool_choice, dict) and tool_choice.get("type") == "function":
        forced = tool_choice.get("name")
        for tool in tools:
            if (tool.get("name") or (tool.get("function") or {}).get("name")) == forced:
                return tool
    return None


def _responses_submit_after_tool(body, request_input):
    """For DSPy ReAct follow-up turns, call ``submit`` after a tool output."""
    tools = body.get("tools") or []
    submit_tool = next(
        (
            tool
            for tool in tools
            if (tool.get("name") or (tool.get("function") or {}).get("name")) == "submit"
        ),
        None,
    )
    if submit_tool is None or len(tools) < 2 or not request_input:
        return None
    last = request_input[-1]
    if last.get("role") != "user" or "turn_budget" not in _extract_text_content(last.get("content")):
        return None
    # Only the latest call matters: a `submit` from an earlier question in the
    # history means this is a new question that still needs the tool.
    last_call = next(
        (item for item in reversed(request_input[:-1]) if item.get("type") == "function_call"),
        None,
    )
    if last_call is None or last_call.get("name") == "submit":
        return None
    if any(
        item.get("type") == "function_call_output" and item.get("call_id") == last_call.get("call_id")
        for item in request_input[:-1]
    ):
        return submit_tool
    return None


def _responses_tool_call_response(body, call_index=1, tool=None):
    response = copy.deepcopy(RESPONSES_RESPONSE)
    response["id"] = "resp-mock-tool-001"
    response["model"] = body.get("model", response["model"])
    response["tools"] = body.get("tools") or []
    tool = tool if tool is not None else body.get("tools", [{}])[0]
    function = tool.get("function", {})
    tool_name = tool.get("name") or function.get("name")
    response["output"] = [
        {
            "type": "function_call",
            "id": f"fc_mock_{call_index:03d}",
            "call_id": f"call_mock_{call_index:03d}",
            "name": tool_name or "get_weather",
            "arguments": json.dumps(mock_tool_arguments(tool)),
            "status": "completed",
        }
    ]
    return response


def _mock_chat_content(body, message_text):
    # CrewAI converter retry, recognised by its schema-conversion system prompt
    # (crewai/translations/en.json, formatted_task_instructions): answer with a
    # PlannerTaskPydanticOutput-shaped body so the conversion succeeds.
    if "Format your final answer according to the following OpenAPI schema" in message_text:
        return json.dumps(
            {
                "list_of_plans_per_task": [
                    {
                        "task_number": 1,
                        "task": "task 1",
                        "plan": (
                            "Step 1: Identify the inputs required for task 1. "
                            "Step 2: Run the appropriate tool. "
                            "Step 3: Summarize the result."
                        ),
                    }
                ]
            }
        )

    # CrewAI CrewPlanner, recognised by the planning agent's role string. One
    # plan per "Task Number N -" marker the planner injects into the message.
    if "Task Execution Planner" in message_text:
        task_count = max(1, message_text.count("Task Number "))
        plans = [
            {
                "task_number": i + 1,
                "task": f"task {i + 1}",
                "plan": (
                    f"Step 1: Identify the inputs required for task {i + 1}. "
                    "Step 2: Run the appropriate tool. "
                    "Step 3: Summarize the result."
                ),
            }
            for i in range(task_count)
        ]
        return json.dumps({"list_of_plans_per_task": plans})

    # langchain-experimental Plan-and-Execute, recognised by the system prompt
    # load_chat_planner injects. PlanningOutputParser splits on "\n\d+\. ".
    if "<END_OF_PLAN>" in message_text:
        return (
            "Plan:\n"
            "1. Identify the inputs required to answer the question.\n"
            "2. Look up the relevant facts.\n"
            "3. Given the above steps taken, please respond to the users original question.\n"
            "<END_OF_PLAN>"
        )

    response_format = body.get("response_format") or {}
    if response_format.get("type") == "json_schema":
        json_schema = response_format.get("json_schema") or {}
        return json.dumps(mock_json_schema_value(json_schema.get("schema")))
    if response_format.get("type") != "json_object":
        return "This is a response from the mock server."

    if "Relevance-Judge" in message_text or "Relevance Evaluator" in message_text:
        return json.dumps(
            {
                "explanation": "The response directly answers the user's question and stays fully on topic.",
                "score": 5,
            }
        )

    return json.dumps(
        {
            "explanation": "The response satisfies the evaluator request.",
            "score": 5,
        }
    )


def _text_protocol_tool_call(body, message_text):
    """Tool call for the Hermes/Nous text protocol, as qwen-agent drives it.

    Those clients advertise tools inside a ``<tools>`` block in the system
    prompt and expect the call back as ``<tool_call>`` JSON in the assistant
    content rather than through the ``tools`` request field.
    """
    if "<tools>" not in message_text or "<tool_call>" not in message_text:
        return None
    if "<tool_response>" in message_text or "<tool_call>" in "".join(
        message.get("content") or ""
        for message in body.get("messages", [])
        if message.get("role") == "assistant"
    ):
        return None

    tools = []
    # The instructions mention an empty <tools></tools> pair before the real
    # one, so every section is scanned rather than just the first.
    for section in re.findall(r"<tools>(.*?)</tools>", message_text, re.DOTALL):
        for line in section.strip().splitlines():
            try:
                tools.append(json.loads(line))
            except ValueError:
                pass
    if not tools:
        return None

    function = tools[0].get("function", tools[0])
    parameters = function.get("parameters")
    if isinstance(parameters, list):
        # These clients describe parameters as a list of named entries rather
        # than as a JSON Schema object.
        parameters = {
            "properties": {
                parameter["name"]: parameter for parameter in parameters
            },
            "required": [
                parameter["name"]
                for parameter in parameters
                if parameter.get("required")
            ],
        }
    arguments = mock_tool_arguments({"parameters": parameters or {}})
    return (
        "<tool_call>\n"
        + json.dumps({"name": function.get("name"), "arguments": arguments})
        + "\n</tool_call>"
    )


def _is_observation(message):
    content = message.get("content")
    if message.get("role") != "user" or not isinstance(content, list) or not content:
        return False
    first = content[0]
    return isinstance(first, dict) and str(first.get("text", "")).startswith("Observation:")


def _final_answer_after_observation(body):
    """The ``final_answer`` tool, when a smolagents observation just came back.

    smolagents replays a tool result as a user message whose text starts with
    ``Observation:`` rather than as a ``tool`` message, so ``should_call_tool``
    never sees the result and would call the same tool on every step.
    """
    messages = body.get("messages", [])
    if not messages or not _is_observation(messages[-1]):
        return None
    for tool in body.get("tools") or []:
        if tool.get("function", tool).get("name") == "final_answer":
            return tool
    return None


def _next_tool_call(body):
    """``(tool, name, call_id)`` to answer this request with, or ``None``."""
    messages = body.get("messages", [])
    final_answer_tool = _final_answer_after_observation(body)
    if final_answer_tool:
        # smolagents sends no assistant ``tool_calls``, so ids come from observations.
        observations = sum(1 for message in messages if _is_observation(message))
        return final_answer_tool, "final_answer", f"call_mock_{observations + 1:03d}"
    if should_call_tool(body):
        tool, tool_name = offered_tool(body)
        return tool, tool_name, f"call_mock_{next_tool_call_index(messages):03d}"
    return None


def _tool_call_response(body, tool, tool_name, call_id):
    resp = copy.deepcopy(CHAT_TOOL_CALL_RESPONSE)
    resp["model"] = body.get("model", resp["model"])
    call = resp["choices"][0]["message"]["tool_calls"][0]
    call["id"] = call_id
    call["function"]["name"] = tool_name
    call["function"]["arguments"] = json.dumps(mock_tool_arguments(tool))
    resp["service_tier"] = _served_service_tier(body)
    return resp


def _stream_tool_call(model, chunk_id, tool, name, call_id, user_text=""):
    """Yield the SSE chunks of a streamed tool call.

    The call arrives split across deltas, name first and arguments after, the
    way OpenAI sends one: a client that only reassembles the first delta is
    wrong in a way a single-chunk mock would hide.
    """
    arguments = json.dumps(mock_tool_arguments(tool))

    for delta in (
        {"id": call_id, "type": "function", "function": {"name": name, "arguments": ""}},
        {"function": {"arguments": arguments}},
    ):
        yield sse(
            {
                "id": chunk_id,
                "object": "chat.completion.chunk",
                "created": 1700000000,
                "model": model,
                "choices": [
                    {
                        "index": 0,
                        "delta": {"tool_calls": [{"index": 0, **delta}]},
                        "finish_reason": None,
                    }
                ],
            }
        )

    yield sse(
        {
            "id": chunk_id,
            "object": "chat.completion.chunk",
            "created": 1700000000,
            "model": model,
            "choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}],
            "usage": _with_usage_details(
                {
                    "prompt_tokens": 50,
                    "completion_tokens": 20,
                    "total_tokens": 70,
                },
                user_text,
            ),
        }
    )

    yield "data: [DONE]\n\n"


# A real 1x1 PNG, so a client that decodes the generated image gets one.
CHAT_OUTPUT_IMAGE_URL = (
    "data:image/png;base64,"
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4z8AAAAMBAQDJ/pLvAAAAAElFTkSuQmCC"
)


def _with_usage_details(usage, user_text):
    """Break usage down by cache and reasoning for ``[MOCK_USAGE_DETAILS]``."""
    if "[MOCK_USAGE_DETAILS]" in user_text:
        usage["prompt_tokens_details"] = {"cached_tokens": 8, "cache_write_tokens": 3}
        usage["completion_tokens_details"] = {"reasoning_tokens": 5}
    return usage


def _with_chat_message_extras(body, message, user_text):
    """Add DeepSeek-style ``reasoning_content`` for ``[MOCK_REASONING_CONTENT]``,
    and OpenRouter-style generated ``images`` when ``modalities`` asks for images."""
    if "[MOCK_REASONING_CONTENT]" in user_text:
        message["reasoning_content"] = "The user asked a question; answer it."
    if "image" in (body.get("modalities") or []):
        message["images"] = [{"type": "image_url", "image_url": {"url": CHAT_OUTPUT_IMAGE_URL}}]
    return message


def _stream_chat_audio(model, chunk_id, body):
    """Yield the SSE chunks of a streamed audio answer.

    Audio arrives in ``delta.audio`` with no ``delta.content``, base64 data and
    transcript split across chunks, the way OpenAI streams it.
    """
    part = CHAT_AUDIO_MESSAGE_PART
    transcript = part["transcript"].split(" ", 2)
    deltas = (
        {"id": part["id"], "data": part["data"][:4], "transcript": " ".join(transcript[:2]) + " "},
        {"data": part["data"][4:], "transcript": transcript[2]},
        {"expires_at": part["expires_at"]},
    )
    for audio in deltas:
        yield sse(
            {
                "id": chunk_id,
                "object": "chat.completion.chunk",
                "created": 1700000000,
                "model": model,
                "choices": [{"index": 0, "delta": {"audio": audio}, "finish_reason": None}],
            }
        )
    yield sse(
        {
            "id": chunk_id,
            "object": "chat.completion.chunk",
            "created": 1700000000,
            "model": model,
            "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
            "usage": {
                "prompt_tokens": 40,
                "prompt_tokens_details": {
                    "audio_tokens": 10 if _has_audio_input(body) else 0,
                    "cached_tokens": 0,
                },
                "completion_tokens": 20,
                "completion_tokens_details": {"audio_tokens": 15, "reasoning_tokens": 0},
                "total_tokens": 60,
            },
        }
    )
    yield "data: [DONE]\n\n"


def _stream_chat(body):
    """Yield SSE chunks for an OpenAI streaming chat completion."""
    model = body.get("model", "gpt-4o-mini")
    chunk_id = "chatcmpl-mock-stream-001"
    role_delta = {"role": "assistant"} if _wants_audio_output(body) else {"role": "assistant", "content": ""}

    yield sse(
        {
            "id": chunk_id,
            "object": "chat.completion.chunk",
            "created": 1700000000,
            "model": model,
            "service_tier": _served_service_tier(body),
            "choices": [{"index": 0, "delta": role_delta, "finish_reason": None}],
        }
    )

    message_text = "\n".join(
        message.get("content", "")
        for message in body.get("messages", [])
        if isinstance(message.get("content"), str)
    )
    user_text = _last_user_text(body)
    empty = "[MOCK_EMPTY_COMPLETION]" in user_text
    sentinel_finish_reason = None if empty else _chat_sentinel_finish_reason(user_text)

    if not (empty or sentinel_finish_reason) and "[MOCK_REASONING_CONTENT]" in user_text:
        yield sse(
            {
                "id": chunk_id,
                "object": "chat.completion.chunk",
                "created": 1700000000,
                "model": model,
                "choices": [
                    {
                        "index": 0,
                        "delta": {"reasoning_content": "The user asked a question; answer it."},
                        "finish_reason": None,
                    }
                ],
            }
        )

    tool_call = None if (empty or sentinel_finish_reason) else _next_tool_call(body)
    if tool_call:
        yield from _stream_tool_call(model, chunk_id, *tool_call, user_text=user_text)
        return
    if not (empty or sentinel_finish_reason) and _wants_audio_output(body):
        yield from _stream_chat_audio(model, chunk_id, body)
        return

    content = None if (empty or sentinel_finish_reason) else _text_protocol_tool_call(body, message_text)
    if (
        content is None
        and not empty
        and sentinel_finish_reason is None
        and (body.get("response_format") or {}).get("type") == "json_schema"
    ):
        content = _mock_chat_content(body, message_text)
    if empty:
        pieces = []
    elif content:
        chunk_size = (len(content) + 1) // 2
        pieces = [content[i : i + chunk_size] for i in range(0, len(content), chunk_size)]
    else:
        pieces = ["This ", "is ", "a ", "mock ", "streamed ", "response."]
    for piece in pieces:
        yield sse(
            {
                "id": chunk_id,
                "object": "chat.completion.chunk",
                "created": 1700000000,
                "model": model,
                "choices": [{"index": 0, "delta": {"content": piece}, "finish_reason": None}],
            }
        )

    yield sse(
        {
            "id": chunk_id,
            "object": "chat.completion.chunk",
            "created": 1700000000,
            "model": model,
            "choices": [
                {
                    "index": 0,
                    "delta": {"content": ""},
                    "finish_reason": sentinel_finish_reason or "stop",
                }
            ],
            "usage": _with_usage_details(
                {
                    "prompt_tokens": 25,
                    "completion_tokens": 0 if empty else 6,
                    "total_tokens": 25 if empty else 31,
                },
                "" if empty else user_text,
            ),
        }
    )

    yield "data: [DONE]\n\n"


@bp.route("/v1/chat/completions", methods=["POST"])
@bp.route("/openai/v1/chat/completions", methods=["POST"])
@bp.route("/openai/deployments/<deployment>/chat/completions", methods=["POST"])
@bp.route("/chat/completions", methods=["POST"])
def chat_completions(deployment=None):
    body = request.get_json(silent=True) or {}
    message_text = "\n".join(
        message.get("content", "") for message in body.get("messages", []) if isinstance(message.get("content"), str)
    )

    # [MOCK_BAD_REQUEST] and [MOCK_EMPTY_COMPLETION] let a scenario exercise the
    # failed-call and zero-output paths of token usage recording, streamed or not.
    user_text = _last_user_text(body)
    if "[MOCK_BAD_REQUEST]" in user_text:
        return CHAT_BAD_REQUEST_ERROR, 400
    if "[MOCK_EMPTY_COMPLETION]" in user_text and not body.get("stream"):
        resp = copy.deepcopy(CHAT_EMPTY_COMPLETION_RESPONSE)
        resp["model"] = body.get("model", resp["model"])
        resp["service_tier"] = _served_service_tier(body)
        return resp

    if body.get("stream"):
        return Response(_stream_chat(body), mimetype="text/event-stream")

    sentinel_finish_reason = _chat_sentinel_finish_reason(user_text)
    if sentinel_finish_reason is not None:
        resp = copy.deepcopy(CHAT_RESPONSE)
        resp["id"] = f"chatcmpl-mock-{sentinel_finish_reason}-001"
        resp["model"] = body.get("model", resp["model"])
        resp["service_tier"] = _served_service_tier(body)
        resp["choices"][0]["finish_reason"] = sentinel_finish_reason
        if sentinel_finish_reason == "length":
            resp["choices"][0]["message"]["content"] = "This is a partial response from the mock server."
        return resp

    # Offered tools with no result for them in this turn: call the tool.
    tool_call = _next_tool_call(body)
    if tool_call:
        resp = _tool_call_response(body, *tool_call)
        _with_usage_details(resp["usage"], user_text)
        _with_chat_message_extras(body, resp["choices"][0]["message"], user_text)
        return resp

    # CrewAI planner natural-retry path: a refusal, then a schema-invalid
    # answer, drives CrewAI through three LLM round-trips under one plan span.
    # The [FORCE_PLANNER_MULTI_CALL] sentinel keeps that to this scenario;
    # other crewai runs take the standard planner branch below.
    if (
        "[FORCE_PLANNER_MULTI_CALL]" in message_text
        and "Task Execution Planner" in message_text
        and body.get("response_format")
    ):
        # First call: beta.parse path -- return refusal so parsed_object=None
        # and CrewAI falls through to the regular create() path.
        resp = copy.deepcopy(CHAT_REFUSAL_RESPONSE)
        resp["model"] = body.get("model", resp["model"])
        resp["service_tier"] = _served_service_tier(body)
        return resp

    if (
        "[FORCE_PLANNER_MULTI_CALL]" in message_text
        and "Task Execution Planner" in message_text
        and not body.get("response_format")
    ):
        # Second call: fall-through create() with NO response_format. Return
        # text the converter will fail to validate as PlannerTaskPydanticOutput,
        # which forces convert_to_model -> handle_partial_json ->
        # convert_with_instructions and a third LLM round-trip.
        resp = copy.deepcopy(CHAT_RESPONSE)
        resp["model"] = body.get("model", resp["model"])
        resp["choices"][0]["message"]["content"] = "I drafted this plan but it is not in the requested schema."
        resp["service_tier"] = _served_service_tier(body)
        return resp

    # Audio input/output: OpenAI reports per-modality (audio) token counts in usage.
    if _has_audio_input(body) or _wants_audio_output(body):
        resp = _chat_audio_response(body)
        resp["model"] = body.get("model", resp["model"])
        resp["service_tier"] = _served_service_tier(body)
        _with_chat_message_extras(body, resp["choices"][0]["message"], user_text)
        return resp

    resp = copy.deepcopy(CHAT_RESPONSE)
    resp["model"] = body.get("model", resp["model"])
    resp["service_tier"] = _served_service_tier(body)
    resp["choices"][0]["message"]["content"] = _text_protocol_tool_call(
        body, message_text
    ) or _mock_chat_content(body, message_text)
    _with_usage_details(resp["usage"], user_text)
    _with_chat_message_extras(body, resp["choices"][0]["message"], user_text)
    return resp


COMPLETION_RESPONSE = {
    "id": "cmpl-mock-001",
    "object": "text_completion",
    "created": 1700000000,
    "model": "gpt-3.5-turbo-instruct",
    "choices": [
        {
            "index": 0,
            "text": "This is a response from the mock server.",
            "logprobs": None,
            "finish_reason": "stop",
        }
    ],
    "usage": {
        "prompt_tokens": 5,
        "completion_tokens": 9,
        "total_tokens": 14,
    },
}


def _stream_completion(body):
    """Yield SSE chunks for a legacy streaming completion."""
    model = body.get("model", COMPLETION_RESPONSE["model"])
    chunk = {
        "id": COMPLETION_RESPONSE["id"],
        "object": "text_completion",
        "created": 1700000000,
        "model": model,
    }
    pieces = ["This ", "is ", "a ", "mock ", "streamed ", "response."]
    for index, piece in enumerate(pieces):
        finish_reason = "stop" if index == len(pieces) - 1 else None
        yield sse(
            {
                **chunk,
                "choices": [
                    {
                        "index": 0,
                        "text": piece,
                        "logprobs": None,
                        "finish_reason": finish_reason,
                    }
                ],
            }
        )
    if (body.get("stream_options") or {}).get("include_usage"):
        yield sse(
            {
                **chunk,
                "choices": [],
                "usage": {
                    "prompt_tokens": 5,
                    "completion_tokens": 6,
                    "total_tokens": 11,
                },
            }
        )
    yield "data: [DONE]\n\n"


@bp.route("/v1/completions", methods=["POST"])
@bp.route("/openai/v1/completions", methods=["POST"])
@bp.route("/openai/deployments/<deployment>/completions", methods=["POST"])
@bp.route("/completions", methods=["POST"])
def completions(deployment=None):
    body = request.get_json(silent=True) or {}
    if body.get("stream"):
        return Response(_stream_completion(body), mimetype="text/event-stream")
    resp = copy.deepcopy(COMPLETION_RESPONSE)
    resp["model"] = body.get("model", resp["model"])
    return resp


@bp.route("/v1/files", methods=["POST"])
@bp.route("/openai/v1/files", methods=["POST"])
@bp.route("/files", methods=["POST"])
def create_file():
    upload = request.files.get("file")
    data = upload.read() if upload is not None else request.get_data()
    filename = (upload.filename if upload is not None and upload.filename else None) or "upload.bin"
    purpose = request.form.get("purpose") or "assistants"
    return {
        "id": "file-mock-001",
        "object": "file",
        "bytes": len(data),
        "created_at": 1700000000,
        "filename": filename,
        "purpose": purpose,
        "status": "processed",
    }


@bp.route("/v1/embeddings", methods=["POST"])
@bp.route("/openai/v1/embeddings", methods=["POST"])
@bp.route("/openai/deployments/<deployment>/embeddings", methods=["POST"])
@bp.route("/embeddings", methods=["POST"])
def embeddings(deployment=None):
    body = request.get_json(silent=True) or {}
    resp = copy.deepcopy(EMBEDDING_RESPONSE)
    resp["model"] = body.get("model", resp["model"])
    # Clients batch a list in one request and index the answers back onto it
    # positionally. A list of numbers is one input given as token ids.
    raw_input = body.get("input")
    if isinstance(raw_input, list) and all(
        isinstance(entry, (str, list)) for entry in raw_input
    ):
        count = len(raw_input)
    else:
        count = 1
    if not raw_input:
        return {
            "error": {
                "type": "invalid_request_error",
                "message": "'input' is a required property",
            }
        }, 400
    default_width = len(EMBEDDING_RESPONSE["data"][0]["embedding"])
    try:
        width = int(body.get("dimensions") or default_width)
    except (TypeError, ValueError):
        width = default_width
    vector = [0.001] * max(1, min(width, default_width * 16))
    resp["data"] = [
        {"object": "embedding", "index": index, "embedding": list(vector)}
        for index in range(count)
    ]
    resp["usage"] = {"prompt_tokens": 8 * count, "total_tokens": 8 * count}
    return resp


def _store_response(body, response, *, stream=False, pending_poll=False):
    # SSE preserves the response's key order, unlike Flask's JSON replies.
    payload = sse(response) if stream else response
    response_hash = hashlib.sha256(
        json.dumps([body, payload], sort_keys=True).encode()
    ).hexdigest()[:16]
    response_id = f"resp-mock-{response_hash}"
    with _RESPONSE_LOCK:
        if pending_poll:
            occurrence = _QUEUED_RESPONSE_COUNTS.get(response_hash, 0) + 1
            _QUEUED_RESPONSE_COUNTS[response_hash] = occurrence
            if occurrence > 1:
                response_id = f"{response_id}-{occurrence}"
            _RUNNING_RESPONSES.add(response_id)
        response["id"] = response_id
        _STORED_RESPONSES[response_id] = copy.deepcopy(response)
        if stream and body.get("background"):
            _RESUMABLE_RESPONSES.add(response_id)


def _start_background_stream(body, response):
    _store_response(body, response, stream=True)
    return Response(_stream_create(response), mimetype="text/event-stream")


@bp.route("/v1/responses", methods=["POST"])
@bp.route("/openai/v1/responses", methods=["POST"])
def responses():
    body = request.get_json(silent=True) or {}
    user_text = _responses_last_user_text(body)
    if "[MOCK_BAD_REQUEST]" in user_text:
        return CHAT_BAD_REQUEST_ERROR, 400
    incomplete = "[MOCK_INCOMPLETE]" in user_text
    store = body.get("store", True)
    stream = body.get("stream")
    background_stream = stream and body.get("background")
    if not incomplete and any(
        tool.get("type") in {"web_search", "web_search_preview", "web_search_preview_2025_03_11"}
        for tool in body.get("tools") or []
    ):
        if stream:
            return {
                "error": {
                    "type": "invalid_request_error",
                    "message": "Mock web search streaming is not supported.",
                }
            }, 400
        resp = copy.deepcopy(RESPONSES_RESPONSE)
        resp["id"] = "resp-mock-web-search-001"
        resp["model"] = body.get("model", resp["model"])
        resp["tools"] = body.get("tools") or []
        resp["output"].insert(
            0,
            {
                "id": "ws_1",
                "type": "web_search_call",
                "status": "completed",
                "action": {"type": "search", "query": "OpenTelemetry"},
            },
        )
        if store:
            _store_response(body, resp)
        return resp
    raw_request_input = body.get("input")
    if isinstance(raw_request_input, list):
        request_input = [item for item in raw_request_input if isinstance(item, dict)]
    else:
        request_input = []
    # Call the first offered tool unless the current turn already called it.
    # Keying on the offered tool rather than on the presence of any
    # function_call_output lets a multi-agent run still exercise the tool of
    # the agent it handed off to, whose own handoff already produced one.
    offered = {
        tool.get("name") or (tool.get("function") or {}).get("name")
        for tool in body.get("tools") or []
    }
    # Scoped to the current turn: a completed call must not stop the same tool
    # from being called again after the user asks a second question.
    called, _ = _responses_called_tool_info(_responses_current_turn(request_input))
    _, call_ids = _responses_called_tool_info(request_input)
    forced_tool = _responses_forced_tool(body) or _responses_submit_after_tool(body, request_input)
    if (
        not incomplete
        and body.get("tools")
        and "agent_reference" not in body
        and (forced_tool is not None or not (offered & called))
    ):
        resp = _responses_tool_call_response(
            body, call_index=len(set(call_ids)) + 1, tool=forced_tool
        )
        if background_stream:
            return _start_background_stream(body, resp)
        if store:
            _store_response(body, resp)
        return resp

    resp = copy.deepcopy(RESPONSES_INCOMPLETE_RESPONSE if incomplete else RESPONSES_RESPONSE)
    resp["model"] = body.get("model", resp["model"])
    resp["tools"] = body.get("tools") or []
    if body.get("instructions") is not None:
        resp["instructions"] = body["instructions"]
    text_format = (body.get("text") or {}).get("format") or {}
    if not incomplete and text_format.get("type") == "json_schema":
        resp["text"] = {"format": text_format}
        resp["output"][0]["content"][0]["text"] = json.dumps(
            mock_json_schema_value(text_format.get("schema"))
        )
    context_management = body.get("context_management") or []
    if any(item.get("type") == "compaction" for item in context_management if isinstance(item, dict)):
        resp["output"][0]["content"][0]["text"] = "Great question. Here is Jevons Paradox in simple terms."
        resp["output"].append(
            {
                "type": "compaction",
                "id": "cmp-mock-001",
                "encrypted_content": "opaque encrypted compaction state from a prior turn",
                "created_by": "server",
            },
        )
    if background_stream:
        return _start_background_stream(body, resp)
    pending_poll = store and body.get("background")
    if store:
        _store_response(body, resp, stream=stream, pending_poll=pending_poll)
    if stream:
        return Response(_stream_response(resp), mimetype="text/event-stream")
    if pending_poll:
        return _unfinished(resp, "queued")
    return resp


def _stream_response(response):
    """Yield the SSE lifecycle of a streaming response that runs to completion."""
    in_progress = _unfinished(response, "in_progress")
    yield sse({"type": "response.created", "sequence_number": 0, "response": in_progress})
    yield sse({"type": "response.in_progress", "sequence_number": 1, "response": in_progress})

    item = copy.deepcopy(response["output"][0])
    sequence = 2
    if item.get("type") == "message":
        added = copy.deepcopy(item)
        added["status"] = "in_progress"
        added["content"] = []
        yield sse(
            {
                "type": "response.output_item.added",
                "sequence_number": sequence,
                "output_index": 0,
                "item": added,
            }
        )
        sequence += 1
        yield sse(
            {
                "type": "response.content_part.added",
                "sequence_number": sequence,
                "item_id": item["id"],
                "output_index": 0,
                "content_index": 0,
                "part": {"type": "output_text", "text": "", "annotations": []},
            }
        )
        sequence += 1
        text = item["content"][0]["text"]
        for word in text.split(" "):
            yield sse(
                {
                    "type": "response.output_text.delta",
                    "sequence_number": sequence,
                    "item_id": item["id"],
                    "output_index": 0,
                    "content_index": 0,
                    "delta": word + " ",
                }
            )
            sequence += 1
        yield sse(
            {
                "type": "response.output_text.done",
                "sequence_number": sequence,
                "item_id": item["id"],
                "output_index": 0,
                "content_index": 0,
                "text": text,
            }
        )
        sequence += 1
        yield sse(
            {
                "type": "response.content_part.done",
                "sequence_number": sequence,
                "item_id": item["id"],
                "output_index": 0,
                "content_index": 0,
                "part": {"type": "output_text", "text": text, "annotations": []},
            }
        )
        sequence += 1
    yield sse(
        {
            "type": "response.output_item.done",
            "sequence_number": sequence,
            "output_index": 0,
            "item": item,
        }
    )
    sequence += 1
    terminal_event = "response.incomplete" if response.get("status") == "incomplete" else "response.completed"
    yield sse({"type": terminal_event, "sequence_number": sequence, "response": response})


def _stream_create(response):
    """Yield SSE lifecycle events for a background streaming create.

    Ends after `response.in_progress` (before completion), modelling a caller
    that disconnects mid-stream and later resumes the response by cursor.
    """
    in_progress = _unfinished(response, "in_progress")
    yield sse({"type": "response.created", "sequence_number": 0, "response": in_progress})
    yield sse({"type": "response.in_progress", "sequence_number": 1, "response": in_progress})


def _unfinished(response, status):
    """Return `response` as reported before its generation completes."""
    unfinished = copy.deepcopy(response)
    unfinished["status"] = status
    unfinished["output"] = []
    unfinished["usage"] = None
    unfinished.pop("incomplete_details", None)
    return unfinished


@bp.route("/v1/responses/<response_id>", methods=["GET"])
@bp.route("/openai/v1/responses/<response_id>", methods=["GET"])
def retrieve_response(response_id):
    # A `failed`-prefixed id lets scenarios fetch a response whose original
    # generation failed, so the fetch_response instrumentation can be exercised
    # against a non-completed status.
    if response_id.startswith("resp-failed"):
        failed = copy.deepcopy(RESPONSES_RESPONSE)
        failed["id"] = response_id
        failed["status"] = "failed"
        failed["output"] = []
        failed["usage"] = None
        failed["error"] = {
            "code": "server_error",
            "message": "The model failed to generate a response.",
        }
        return dict(failed)
    if response_id.startswith("resp-incomplete"):
        incomplete = copy.deepcopy(RESPONSES_INCOMPLETE_RESPONSE)
        incomplete["id"] = response_id
        return dict(incomplete)
    if response_id.startswith("resp-cancelled"):
        cancelled = copy.deepcopy(RESPONSES_RESPONSE)
        cancelled["id"] = response_id
        cancelled["status"] = "cancelled"
        cancelled["output"] = []
        cancelled["usage"] = None
        return dict(cancelled)
    stream = request.args.get("stream", "").lower() in ("1", "true")
    with _RESPONSE_LOCK:
        stored = _STORED_RESPONSES.get(response_id)
        resumable = response_id in _RESUMABLE_RESPONSES
        in_progress = not stream and response_id in _RUNNING_RESPONSES
        if in_progress and request.method == "GET":
            _RUNNING_RESPONSES.remove(response_id)
    if stored is None:
        stored = copy.deepcopy(RESPONSES_RESPONSE)
        stored["id"] = response_id
        if response_id.startswith("resp-stream"):
            stored["instructions"] = "You are a helpful assistant."
            resumable = True
    # A streaming retrieve resumes the response stream from `starting_after`,
    # OpenAI's cursor for the last event the caller already received.
    if stream:
        if not resumable:
            return {
                "error": {
                    "type": "invalid_request_error",
                    "message": "No resumable background stream for this response.",
                }
            }, 400
        starting_after = request.args.get("starting_after")
        return Response(_stream_retrieve(stored, starting_after), mimetype="text/event-stream")
    if in_progress:
        return _unfinished(stored, "in_progress")
    return dict(stored)


def _stream_retrieve(response, starting_after):
    """Yield SSE events resuming a stored response stream after `starting_after`."""
    sequence_number = int(starting_after) + 1 if starting_after is not None else 0
    terminal_event = "response.incomplete" if response.get("status") == "incomplete" else "response.completed"
    yield sse(
        {
            "type": terminal_event,
            "sequence_number": sequence_number,
            "response": response,
        }
    )
