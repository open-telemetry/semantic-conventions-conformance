# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""A three-level agent delegation run across two model IDs.

This is a workload, not an assertion of the proposed direct or inclusive usage
semantics in semantic-conventions-genai #695. The parent resumes after each
agent-as-tool invocation, so both the parent and descendants make model calls.
"""

from agents import Agent, ModelSettings, RunConfig, RunHooks, Runner
from agents.tool import FunctionTool


class _DelegationHooks(RunHooks):
    def __init__(self) -> None:
        self.completed: list[str] = []

    async def on_tool_end(self, context, agent, tool, result) -> None:
        if isinstance(tool, FunctionTool):
            self.completed.append(tool.name)


def run_nested_agent(search: FunctionTool) -> None:
    hooks = _DelegationHooks()
    researcher = Agent(
        name="researcher",
        instructions="Use the search tool, then summarize the result.",
        model="gpt-4o",
        model_settings=ModelSettings(max_tokens=100, temperature=0.5),
        tools=[search],
    )
    coordinator = Agent(
        name="coordinator",
        instructions="Ask the researcher to investigate, then summarize.",
        model="gpt-4o-mini",
        model_settings=ModelSettings(max_tokens=100, temperature=0.5),
        tools=[
            researcher.as_tool(
                tool_name="research",
                tool_description="Delegate research to another agent.",
                hooks=hooks,
                failure_error_function=None,
                max_turns=4,
            )
        ],
    )
    Runner.run_sync(
        coordinator,
        "Investigate this test question.",
        hooks=hooks,
        max_turns=4,
        run_config=RunConfig(
            workflow_name="conformance_nested_agent",
            group_id="conv_nested_agent",
        ),
    )
    # A successful final answer alone does not prove the nested exchange ran.
    if hooks.completed != ["search", "research"]:
        raise RuntimeError(
            f"Expected nested tool completions, got {hooks.completed}"
        )


def main() -> None:
    search = Agent(
        name="web_search",
        instructions="Return a search result.",
        model="gpt-4o-mini",
        model_settings=ModelSettings(max_tokens=100, temperature=0.5),
    )
    run_nested_agent(
        search.as_tool(
            tool_name="search",
            tool_description="Delegate search to another agent.",
            failure_error_function=None,
            max_turns=2,
        )
    )


if __name__ == "__main__":
    main()
