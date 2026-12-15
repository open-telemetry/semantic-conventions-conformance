# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: one A2A read of a task the agent already holds.

Shared by every implementation under ``a2a-sdk/``, which is what makes their
results comparable. Nothing here turns instrumentation on, and nothing here
may: naming one would defeat the sharing.

The task is put in the agent's store before the client connects, rather than
opened by a message, so the run is the read and nothing else.
"""

import asyncio

from a2a.server.context import ServerCallContext
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import GetTaskRequest, Task, TaskState, TaskStatus
from scenarios.common import connect


async def main() -> None:
    task_store = InMemoryTaskStore()
    await task_store.save(
        Task(
            id="task-1",
            context_id="context-1",
            status=TaskStatus(state=TaskState.TASK_STATE_COMPLETED),
        ),
        ServerCallContext(),
    )
    async with connect(task_store=task_store) as client:
        await client.get_task(GetTaskRequest(id="task-1"))


def run() -> None:
    asyncio.run(main())
