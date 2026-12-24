# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: google-genai Interactions API function tool calling.

Two round trips chained by ``previous_interaction_id``: the model requests a
function call and the scenario returns a ``FunctionResultStep``.
"""

from google import genai
from google.genai.interactions import (
    Function,
    FunctionCallStep,
    FunctionResultStep,
    TextContent,
)

MODEL = "gemini-2.5-flash"
TOOLS = [
    Function(
        name="get_current_weather",
        description="Get the current weather in a given location.",
        parameters={
            "type": "object",
            "properties": {
                "location": {
                    "type": "string",
                    "description": "The city and state, e.g. Boston, MA",
                },
            },
            "required": ["location"],
        },
    ),
]

GENERATION_CONFIG = {"max_output_tokens": 100, "temperature": 0.5}

client = genai.Client()
first = client.interactions.create(
    model=MODEL,
    system_instruction="You are a helpful assistant.",
    input="What's the weather in Seattle today?",
    tools=TOOLS,
    generation_config=GENERATION_CONFIG,
)

call_steps = [
    step for step in (first.steps or []) if isinstance(step, FunctionCallStep)
]
if not call_steps:
    raise ValueError(
        "Expected at least one function call step in the first turn"
    )

client.interactions.create(
    model=MODEL,
    system_instruction="You are a helpful assistant.",
    previous_interaction_id=first.id,
    input=[
        FunctionResultStep(
            call_id=step.id,
            name=step.name,
            result=[
                TextContent(
                    text=(
                        f"70 degrees and sunny in "
                        f"{(step.arguments or {}).get('location', 'Seattle')}"
                    )
                )
            ],
        )
        for step in call_steps
    ],
    tools=TOOLS,
    generation_config=GENERATION_CONFIG,
)
