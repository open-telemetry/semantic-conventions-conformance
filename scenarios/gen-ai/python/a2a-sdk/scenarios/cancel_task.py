# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: a streamed message send whose task is cancelled.

Shared by every implementation under ``a2a-sdk/``, which is what makes their
results comparable. Nothing here turns instrumentation on, and nothing here
may: naming one would defeat the sharing.

The agent starts work on the task and keeps at it. Once the stream reports
the work, the client cancels the task with a second call and reads the
stream to its end, where the task is cancelled. The run is the streaming
call and the cancellation, on both sides.
"""

import asyncio

from a2a.helpers import new_task_from_user_message
from a2a.server.agent_execution import RequestContext
from a2a.server.events import EventQueue
from a2a.server.tasks import TaskUpdater
from a2a.types import CancelTaskRequest, SendMessageRequest, TaskState
from scenarios.common import StubAgent, connect, user_message

# Cancelling the task ends the agent's wait well before this. A lost
# cancellation fails the run first, through the client's read timeout.
WORK_SECONDS = 30


class WorkingAgent(StubAgent):
    async def execute(
        self, context: RequestContext, event_queue: EventQueue
    ) -> None:
        if context.current_task is None:
            await event_queue.enqueue_event(
                new_task_from_user_message(context.message)
            )
        updater = TaskUpdater(event_queue, context.task_id, context.context_id)
        await updater.start_work()
        # Cancelling the task cancels this wait.
        await asyncio.sleep(WORK_SECONDS)
        raise RuntimeError("the task was not cancelled")


async def main() -> None:
    async with connect(streaming=True, agent=WorkingAgent()) as client:
        request = SendMessageRequest(message=user_message())
        state = None
        async for response in client.send_message(request):
            if not response.HasField("status_update"):
                continue
            update = response.status_update
            state = update.status.state
            if state == TaskState.TASK_STATE_WORKING:
                await client.cancel_task(CancelTaskRequest(id=update.task_id))
        if state != TaskState.TASK_STATE_CANCELED:
            raise RuntimeError("the stream did not end cancelled")


def run() -> None:
    asyncio.run(main())
