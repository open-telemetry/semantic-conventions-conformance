# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: Agno OpenAIResponses with tool calling."""

from agno.models.message import Message
from agno.models.openai.responses import OpenAIResponses
from agno.tools.function import Function


def get_current_weather(location: str) -> str:
    """Get the current weather in a given location."""
    return f"70 degrees and sunny in {location}"


model = OpenAIResponses(
    id="gpt-4o-mini", temperature=0.5, max_output_tokens=100
)
model.response(
    messages=[
        Message(role="system", content="You are a helpful assistant."),
        Message(role="user", content="What's the weather in Seattle today?"),
    ],
    tools=[Function.from_callable(get_current_weather)],
)
