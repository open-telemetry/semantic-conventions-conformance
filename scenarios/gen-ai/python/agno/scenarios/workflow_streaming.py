# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: streamed Agno workflow run."""

from agno.models.message import Message
from agno.models.openai import OpenAIChat
from agno.workflow import Step, StepInput, StepOutput, Workflow

model = OpenAIChat(id="gpt-4o-mini", temperature=0.5, max_tokens=100)


def answer(step_input: StepInput) -> StepOutput:
    response = model.response(
        messages=[
            Message(role="system", content="You are a helpful assistant."),
            Message(role="user", content=step_input.input),
        ]
    )
    return StepOutput(content=response.content)


workflow = Workflow(
    name="conformance_workflow",
    steps=[Step(name="answer", executor=answer)],
)

for _ in workflow.run("Say this is a test", stream=True):
    pass
