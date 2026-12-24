# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: background Agno workflow run."""

import asyncio

from agno.models.message import Message
from agno.models.openai import OpenAIChat
from agno.workflow import Step, StepInput, StepOutput, Workflow

model = OpenAIChat(id="gpt-4o-mini", temperature=0.5, max_tokens=100)


async def answer(step_input: StepInput) -> StepOutput:
    response = await model.aresponse(
        messages=[
            Message(role="system", content="You are a helpful assistant."),
            Message(role="user", content=step_input.input),
        ]
    )
    return StepOutput(content=response.content)


async def main() -> None:
    workflow = Workflow(
        name="conformance_workflow",
        steps=[Step(name="answer", executor=answer)],
    )
    await workflow.arun(
        "Say this is a test",
        background=True,
        user_id="user-1",
        session_id="session-bg",
    )
    current = asyncio.current_task()
    await asyncio.gather(*[t for t in asyncio.all_tasks() if t is not current])


asyncio.run(main())
