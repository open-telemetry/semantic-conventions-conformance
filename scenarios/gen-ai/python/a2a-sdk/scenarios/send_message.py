# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: one blocking A2A message send.

Shared by every implementation under ``a2a-sdk/``, which is what makes their
results comparable. Nothing here turns instrumentation on, and nothing here
may: naming one would defeat the sharing.

The client waits for the agent to complete the task the message opens, so
the run is one client span and the server span it reaches.
"""

import asyncio

from a2a.types import SendMessageRequest
from scenarios.common import connect, user_message


async def main() -> None:
    async with connect() as client:
        request = SendMessageRequest(message=user_message())
        async for _ in client.send_message(request):
            pass


def run() -> None:
    asyncio.run(main())
