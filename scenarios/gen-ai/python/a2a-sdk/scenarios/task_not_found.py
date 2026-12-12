# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: one A2A read of a task the agent does not hold.

Shared by every implementation under ``a2a-sdk/``, which is what makes their
results comparable. Nothing here turns instrumentation on, and nothing here
may: naming one would defeat the sharing.

The agent answers with the protocol's task-not-found error, which is the
point: the run is a failed call on both sides. That error is expected and
caught; any other still fails the scenario.
"""

import asyncio

from a2a.types import GetTaskRequest
from a2a.utils.errors import TaskNotFoundError
from scenarios.common import connect


async def main() -> None:
    async with connect() as client:
        try:
            await client.get_task(GetTaskRequest(id="missing-task"))
        except TaskNotFoundError:
            pass
        else:
            raise RuntimeError("the agent returned a task it does not hold")


def run() -> None:
    asyncio.run(main())
