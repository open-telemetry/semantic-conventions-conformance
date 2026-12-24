# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""What every A2A scenario shares: a stub agent, and a client connected to it.

Shared by every implementation under ``a2a-sdk/``. Nothing here turns
instrumentation on, and nothing here may: naming one would defeat the sharing.

The agent is served over JSON-RPC on a local port, in the same process as the
client, so one run records both sides of every exchange. No model is behind
it: the stub agent opens a task for the message it receives, starts work on
it and completes it, and a scenario that needs another outcome serves its
own.

Every request is scoped to a tenant, through the agent's interface, and the
first message references an earlier task. The conventions have an attribute
for each, so a run that left them out could not tell a gap from a missing
stimulus.
"""

import asyncio
import socket
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
import uvicorn
from a2a.client import Client, ClientConfig, create_client
from a2a.helpers import new_task_from_user_message
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.server.request_handlers import DefaultRequestHandlerV2
from a2a.server.routes import create_agent_card_routes, create_jsonrpc_routes
from a2a.server.tasks import InMemoryTaskStore, TaskStore, TaskUpdater
from a2a.types import (
    AgentCapabilities,
    AgentCard,
    AgentInterface,
    AgentSkill,
    Message,
    Part,
    Role,
)
from a2a.utils.constants import PROTOCOL_VERSION_1_0, TransportProtocol
from starlette.applications import Starlette


class StubAgent(AgentExecutor):
    async def execute(
        self, context: RequestContext, event_queue: EventQueue
    ) -> None:
        if context.current_task is None:
            await event_queue.enqueue_event(
                new_task_from_user_message(context.message)
            )
        updater = TaskUpdater(event_queue, context.task_id, context.context_id)
        await updater.start_work()
        await updater.complete()

    async def cancel(
        self, context: RequestContext, event_queue: EventQueue
    ) -> None:
        updater = TaskUpdater(event_queue, context.task_id, context.context_id)
        await updater.cancel()


def user_message() -> Message:
    return Message(
        role=Role.ROLE_USER,
        message_id="message-1",
        reference_task_ids=["task-0"],
        parts=[Part(text="Say this is a test")],
    )


@asynccontextmanager
async def connect(
    *,
    streaming: bool = False,
    task_store: TaskStore | None = None,
    agent: AgentExecutor | None = None,
) -> AsyncIterator[Client]:
    """Serve ``agent``, the stub agent by default, and yield a client."""
    # Bound before the card is written, so the card names the port the
    # server then listens on.
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    port = listener.getsockname()[1]

    card = AgentCard(
        name="weather_assistant",
        description="Answers the question it is given",
        version="1.0.0",
        supported_interfaces=[
            AgentInterface(
                url=f"http://127.0.0.1:{port}/",
                protocol_binding=TransportProtocol.JSONRPC,
                protocol_version=PROTOCOL_VERSION_1_0,
                tenant="tenant-1",
            )
        ],
        capabilities=AgentCapabilities(streaming=True),
        default_input_modes=["text/plain"],
        default_output_modes=["text/plain"],
        skills=[
            AgentSkill(
                id="answer",
                name="Answer",
                description="Answers the question it is given",
                tags=["test"],
            )
        ],
    )
    handler = DefaultRequestHandlerV2(
        agent_executor=agent or StubAgent(),
        task_store=task_store or InMemoryTaskStore(),
        agent_card=card,
    )
    app = Starlette(
        routes=[
            *create_jsonrpc_routes(handler, "/"),
            *create_agent_card_routes(card),
        ]
    )
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
    serving = asyncio.create_task(server.serve(sockets=[listener]))
    while not server.started and not serving.done():
        await asyncio.sleep(0.01)
    if serving.done():
        await serving
        raise RuntimeError("stub agent exited before starting")

    try:
        async with httpx.AsyncClient() as http:
            client = await create_client(
                card, ClientConfig(streaming=streaming, httpx_client=http)
            )
            try:
                yield client
            finally:
                await client.close()
    finally:
        server.should_exit = True
        await serving
