# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: a task that stops for input and is then completed.

Shared by every implementation under ``a2a-sdk/``, which is what makes their
results comparable. Nothing here turns instrumentation on, and nothing here
may: naming one would defeat the sharing.

The agent answers the first message by asking for input, which interrupts
the task. The client replies on the same task and the agent completes it.
The run is two blocking sends, on both sides: the one the task stops on
and the one that resumes it.
"""

import asyncio

from a2a.client import Client
from a2a.helpers import new_task_from_user_message
from a2a.server.agent_execution import RequestContext
from a2a.server.events import EventQueue
from a2a.server.tasks import TaskUpdater
from a2a.types import (
    Message,
    Part,
    Role,
    SendMessageRequest,
    Task,
    TaskState,
)
from scenarios.common import StubAgent, connect, user_message


class AskingAgent(StubAgent):
    async def execute(
        self, context: RequestContext, event_queue: EventQueue
    ) -> None:
        updater = TaskUpdater(event_queue, context.task_id, context.context_id)
        if context.current_task is None:
            await event_queue.enqueue_event(
                new_task_from_user_message(context.message)
            )
            await updater.start_work()
            await updater.requires_input(
                updater.new_agent_message([Part(text="Which city?")])
            )
            return
        await updater.start_work()
        await updater.complete()


async def send(client: Client, message: Message) -> Task:
    task = None
    async for response in client.send_message(
        SendMessageRequest(message=message)
    ):
        if response.HasField("task"):
            task = response.task
    if task is None:
        raise RuntimeError("the agent answered without a task")
    return task


async def main() -> None:
    async with connect(agent=AskingAgent()) as client:
        task = await send(client, user_message())
        if task.status.state != TaskState.TASK_STATE_INPUT_REQUIRED:
            raise RuntimeError("the agent did not ask for input")
        reply = Message(
            role=Role.ROLE_USER,
            message_id="message-2",
            task_id=task.id,
            context_id=task.context_id,
            parts=[Part(text="Madrid")],
        )
        task = await send(client, reply)
        if task.status.state != TaskState.TASK_STATE_COMPLETED:
            raise RuntimeError("the reply did not complete the task")


def run() -> None:
    asyncio.run(main())
