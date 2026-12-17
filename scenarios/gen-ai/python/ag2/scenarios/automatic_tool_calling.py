# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: an AG2 agent run that calls a tool.

The tool actually runs, which is the point: an agent framework executes the
call itself rather than handing it back, so the tool execution is a span of
its own and not just a message in the next request.
"""

import asyncio
from collections.abc import Iterable

from ag2 import Agent
from ag2.config import OpenAICompletionsConfig
from ag2.middleware.base import MiddlewareFactory

AGENT_NAME = "weather_assistant"


def get_current_weather(location: str) -> str:
    """Get the current weather in a given location."""
    return f"70 degrees and sunny in {location}"


def run(middleware: Iterable[MiddlewareFactory] = ()) -> None:
    agent = Agent(
        AGENT_NAME,
        prompt="You are a helpful assistant.",
        config=OpenAICompletionsConfig(
            model="gpt-4o-mini", max_tokens=100, temperature=0.5
        ),
        tools=[get_current_weather],
        middleware=middleware,
    )
    asyncio.run(agent.ask("What's the weather in Seattle today?"))


if __name__ == "__main__":
    run()
