# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: QwenPaw runtime command error handling."""

import asyncio
from types import SimpleNamespace

from qwenpaw.runtime.hooks import HookRegistry
from qwenpaw.runtime.runtime import Runtime
from qwenpaw.runtime.slash_command_registry import (
    CommandSpec,
    SlashCommandRegistry,
)
from qwenpaw.schemas import AgentRequest, Message, Role, TextContent


async def _fail(ctx: object, args: str) -> None:
    del ctx, args
    raise ConnectionError("conformance failure")


async def main() -> None:
    commands = SlashCommandRegistry()
    commands.register(CommandSpec(name="fail", handler=_fail))
    workspace = SimpleNamespace(
        agent_id="conformance-agent",
        workspace_dir=None,
        _config=SimpleNamespace(name="Friday"),
        plugins=SimpleNamespace(
            hook_registry=HookRegistry(),
            slash_command_registry=commands,
        ),
    )
    runtime = Runtime(workspace=workspace, app_services=None)
    request = AgentRequest(
        input=[Message(role=Role.USER, content=[TextContent(text="/fail")])],
        session_id="sess-conformance",
    )
    try:
        async for _ in runtime.run(request):
            pass
    except ConnectionError:
        pass


asyncio.run(main())
