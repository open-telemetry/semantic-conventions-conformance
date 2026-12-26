# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: streamed google-genai automatic function calling.

Same exchange as automatic_tool_calling.py, delivered through
``generate_content_stream`` so streaming timing metrics and streamed tool
execution are both exercised.
"""

from google import genai
from google.genai import types


def get_current_weather(location: str) -> str:
    """Get the current weather in a given location.

    Args:
        location: The city and state, e.g. Boston, MA
    """
    return f"70 degrees and sunny in {location}"


client = genai.Client()

stream = client.models.generate_content_stream(
    model="gemini-2.0-flash",
    contents="What's the weather in Seattle today?",
    config=types.GenerateContentConfig(
        system_instruction="You are a helpful assistant.",
        tools=[get_current_weather],
        max_output_tokens=100,
        temperature=0.5,
    ),
)

for _ in stream:
    pass
