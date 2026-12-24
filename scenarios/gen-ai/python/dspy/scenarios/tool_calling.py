# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: DSPy LM two-turn tool calling."""

import dspy

lm = dspy.LM("openai/gpt-4o-mini", model_type="chat", cache=False)
weather_tool = dspy.lm15.FunctionTool(
    name="get_current_weather",
    description="Get the current weather in a given location.",
    parameters={
        "type": "object",
        "properties": {
            "location": {
                "type": "string",
                "description": "The city and state, e.g. Boston, MA",
            }
        },
        "required": ["location"],
    },
)
config = dspy.lm15.Config(max_tokens=100, temperature=0.5)
messages = [
    dspy.lm15.Message(
        role="user",
        parts=[
            dspy.lm15.TextPart(text="What's the weather in Seattle today?")
        ],
    )
]

first = lm(
    dspy.lm15.Request(
        model=lm.model,
        system="You are a helpful assistant.",
        messages=messages,
        tools=(weather_tool,),
        config=config,
    )
)
tool_calls = [
    part
    for part in first.message.parts
    if isinstance(part, dspy.lm15.ToolCallPart)
]
if not tool_calls:
    raise ValueError("Expected at least one tool call in the first turn")

messages.append(first.message)
messages.append(
    dspy.lm15.Message(
        role="tool",
        parts=[
            dspy.lm15.ToolResultPart(
                id=call.id,
                name=call.name,
                content=(
                    dspy.lm15.TextPart(
                        text=f"70 degrees and sunny in {call.input['location']}"
                    ),
                ),
            )
            for call in tool_calls
        ],
    )
)

lm(
    dspy.lm15.Request(
        model=lm.model,
        system="You are a helpful assistant.",
        messages=messages,
        tools=(weather_tool,),
        config=config,
    )
)
