# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: OpenAI tool calling, through langchain.

Two round trips driven by hand, matching openai/scenarios/tool_calling.py:
the tool definitions and the requested call, then the tool result travelling
back as input. langchain binds the tool as a schema and does not run it: the result is
built here, so no tool executes and no execute_tool span is emitted. Running
the tool is what automatic_tool_calling covers, in the agentic directory.
"""

from langchain_core.messages import ToolMessage
from langchain_openai import ChatOpenAI

TOOL = {
    "type": "function",
    "function": {
        "name": "get_current_weather",
        "description": "Get the current weather in a given location",
        "parameters": {
            "type": "object",
            "properties": {
                "location": {
                    "type": "string",
                    "description": "The city and state, e.g. Boston, MA",
                },
            },
            "required": ["location"],
        },
    },
}

model = ChatOpenAI(model="gpt-4o-mini", max_tokens=100, temperature=0.5)
with_tools = model.bind_tools([TOOL])

messages = [
    ("system", "You are a helpful assistant."),
    ("human", "What's the weather in Seattle today?"),
]

answer = with_tools.invoke(messages)
if not answer.tool_calls:
    raise ValueError("Expected at least one tool call in the first turn")
messages.append(answer)
for call in answer.tool_calls:
    if not isinstance(call["id"], str) or not call["id"]:
        raise ValueError("Missing tool call ID")
    if call["name"] != "get_current_weather":
        raise ValueError("Expected a get_current_weather tool call")
    location = call["args"]["location"]
    if not isinstance(location, str) or not location:
        raise ValueError("Expected a non-empty location argument")
    messages.append(
        ToolMessage(
            content=f"70 degrees and sunny in {location}",
            tool_call_id=call["id"],
        )
    )

with_tools.invoke(messages)
