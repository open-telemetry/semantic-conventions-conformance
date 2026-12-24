# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: standalone CrewAI Agent.kickoff with a tool."""

from crewai import LLM, Agent
from crewai.tools import tool


@tool("get_current_weather")
def get_current_weather(location: str) -> str:
    """Get the current weather in a given location."""
    return f"70 degrees and sunny in {location}"


agent = Agent(
    role="weather_assistant",
    goal="Answer the question you are given",
    backstory="You are a helpful assistant.",
    llm=LLM(model="openai/gpt-4o-mini", temperature=0.5, max_tokens=100),
    tools=[get_current_weather],
)

agent.kickoff("What's the weather in Seattle today?")
