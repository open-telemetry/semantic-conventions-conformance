# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: openai Responses API tool calling.

Two round trips matching tool_calling.py, using the flat Responses API tool
definition and ``function_call_output`` input items.
"""

import json

from openai import OpenAI

MODEL = "gpt-4o-mini"
TOOL = {
    "type": "function",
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
        "additionalProperties": False,
    },
    "strict": True,
}

client = OpenAI()
first = client.responses.create(
    model=MODEL,
    instructions="You are a helpful assistant.",
    input="What's the weather in Seattle today?",
    tools=[TOOL],
    tool_choice="auto",
    max_output_tokens=100,
    temperature=0.5,
)

function_calls = [
    item for item in first.output if item.type == "function_call"
]
if not function_calls:
    raise ValueError("Expected at least one function call in the first turn")

conversation = [
    {"role": "user", "content": "What's the weather in Seattle today?"},
    *(item.model_dump(exclude_none=True) for item in first.output),
]
for call in function_calls:
    location = json.loads(call.arguments)["location"]
    conversation.append(
        {
            "type": "function_call_output",
            "call_id": call.call_id,
            "output": f"70 degrees and sunny in {location}",
        }
    )

client.responses.create(
    model=MODEL,
    instructions="You are a helpful assistant.",
    input=conversation,
    tools=[TOOL],
    tool_choice="auto",
    max_output_tokens=100,
    temperature=0.5,
)
