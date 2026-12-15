# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: an anthropic message with tool use.

Two round trips, matching every other library's tool-calling scenario: the
tool definitions and the requested call, then the tool result travelling back
as input.
"""

from anthropic import Anthropic

MODEL = "claude-sonnet-4-20250514"
TOOL = {
    "name": "get_current_weather",
    "description": "Get the current weather in a given location",
    "input_schema": {
        "type": "object",
        "properties": {
            "location": {
                "type": "string",
                "description": "The city and state, e.g. Boston, MA",
            },
        },
        "required": ["location"],
    },
}

client = Anthropic()
messages = [
    {"role": "user", "content": "What's the weather in Seattle today?"}
]

first = client.messages.create(
    model=MODEL,
    system="You are a helpful assistant.",
    messages=messages,
    tools=[TOOL],
    max_tokens=100,
    extra_body={"temperature": 0.5},
)

tool_calls = [block for block in first.content if block.type == "tool_use"]
if not tool_calls:
    raise ValueError("Expected at least one tool call in the first turn")
results = []
for call in tool_calls:
    if not isinstance(call.id, str) or not call.id:
        raise ValueError("Missing tool call ID")
    if call.name != "get_current_weather":
        raise ValueError("Expected a get_current_weather tool call")
    location = call.input["location"]
    if not isinstance(location, str) or not location:
        raise ValueError("Expected a non-empty location argument")
    results.append(
        {
            "type": "tool_result",
            "tool_use_id": call.id,
            "content": f"70 degrees and sunny in {location}",
        }
    )

messages.append({"role": "assistant", "content": first.content})
messages.append(
    {
        "role": "user",
        "content": results,
    }
)

client.messages.create(
    model=MODEL,
    system="You are a helpful assistant.",
    messages=messages,
    tools=[TOOL],
    max_tokens=100,
    extra_body={"temperature": 0.5},
)
