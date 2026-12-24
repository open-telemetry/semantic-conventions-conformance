# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: a DSPy ReAct agent run that executes a tool."""

import dspy


def get_current_weather(location: str) -> str:
    """Get the current weather in a given location."""
    return f"70 degrees and sunny in {location}"


dspy.configure(
    lm=dspy.LM(
        "openai/gpt-4o-mini",
        temperature=0.5,
        max_tokens=100,
        cache=False,
    )
)

agent = dspy.ReAct("question -> answer", tools=[get_current_weather])
agent(question="What's the weather in Seattle today?")
