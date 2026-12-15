# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: google-genai function calling.

Two round trips, matching every other library's tool-calling scenario: the
tool declarations and the requested call, then the function response
travelling back as input. Automatic function calling is off, so the exchange
stays visible to the instrumentation as two model calls rather than one.
"""

from google import genai
from google.genai import types

MODEL = "gemini-2.0-flash"
TOOL = types.Tool(
    function_declarations=[
        types.FunctionDeclaration(
            name="get_current_weather",
            description="Get the current weather in a given location",
            parameters=types.Schema(
                type="OBJECT",
                properties={
                    "location": types.Schema(
                        type="STRING",
                        description="The city and state, e.g. Boston, MA",
                    ),
                },
                required=["location"],
            ),
        )
    ]
)
CONFIG = types.GenerateContentConfig(
    system_instruction="You are a helpful assistant.",
    tools=[TOOL],
    automatic_function_calling=types.AutomaticFunctionCallingConfig(
        disable=True
    ),
    max_output_tokens=100,
    temperature=0.5,
)

client = genai.Client()
contents = [
    types.Content(
        role="user",
        parts=[types.Part(text="What's the weather in Seattle today?")],
    )
]

first = client.models.generate_content(
    model=MODEL, contents=contents, config=CONFIG
)

tool_calls = first.function_calls
if not tool_calls:
    raise ValueError("Expected at least one tool call in the first turn")
parts = []
for call in tool_calls:
    if call.name != "get_current_weather":
        raise ValueError("Expected a get_current_weather tool call")
    location = call.args["location"]
    if not isinstance(location, str) or not location:
        raise ValueError("Expected a non-empty location argument")
    parts.append(
        types.Part(
            function_response=types.FunctionResponse(
                id=call.id,
                name=call.name,
                response={"weather": f"70 degrees and sunny in {location}"},
            ),
        )
    )

contents.append(first.candidates[0].content)
contents.append(
    types.Content(
        role="user",
        parts=parts,
    )
)

client.models.generate_content(model=MODEL, contents=contents, config=CONFIG)
