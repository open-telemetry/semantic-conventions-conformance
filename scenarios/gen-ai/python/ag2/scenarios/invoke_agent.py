# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: a single AG2 agent run.

Shared by every implementation under ``ag2/``, which is what makes their
results comparable. Nothing here turns instrumentation on, and nothing here
may: naming one would defeat the sharing. AG2 attaches telemetry as agent
middleware, so ``run`` takes whatever middleware the implementation hands it.

No tools, so the run is the agent and the model call it makes and nothing
else. That is what makes the agent span readable on its own.
"""

import asyncio
from collections.abc import Iterable

from ag2 import Agent
from ag2.config import OpenAICompletionsConfig
from ag2.middleware.base import MiddlewareFactory

AGENT_NAME = "weather_assistant"


def run(middleware: Iterable[MiddlewareFactory] = ()) -> None:
    agent = Agent(
        AGENT_NAME,
        prompt="You are a helpful assistant.",
        config=OpenAICompletionsConfig(
            model="gpt-4o-mini", max_tokens=100, temperature=0.5
        ),
        middleware=middleware,
    )
    asyncio.run(agent.ask("Say this is a test"))


if __name__ == "__main__":
    run()
