# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: one A2A message send, streamed to the end.

Shared by every implementation under ``a2a-sdk/``, which is what makes their
results comparable. Nothing here turns instrumentation on, and nothing here
may: naming one would defeat the sharing.

The same send as ``send_message``, over the streaming method. The agent
reports the task it opens, the start of work and its completion as separate
events, and the client reads every one of them.
"""

import asyncio

from a2a.types import SendMessageRequest
from scenarios.common import connect, user_message


async def main() -> None:
    async with connect(streaming=True) as client:
        request = SendMessageRequest(message=user_message())
        async for _ in client.send_message(request):
            pass


def run() -> None:
    asyncio.run(main())
