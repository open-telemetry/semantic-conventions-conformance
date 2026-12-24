# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: a single QwenPaw runtime agent turn."""

import asyncio
from types import SimpleNamespace

from agentscope.message import Msg, TextBlock
from qwenpaw.runtime.hooks import HookRegistry
from qwenpaw.runtime.runtime import Runtime
from qwenpaw.runtime.slash_command_registry import (
    CommandSpec,
    SlashCommandRegistry,
)
from qwenpaw.schemas import AgentRequest, Message, Role, TextContent


async def _reply(ctx: object, args: str) -> Msg:
    del ctx, args
    return Msg(
        name="Friday",
        role="assistant",
        content=[TextBlock(type="text", text="This is a test reply.")],
    )


async def main() -> None:
    commands = SlashCommandRegistry()
    commands.register(CommandSpec(name="test", handler=_reply))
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
        input=[Message(role=Role.USER, content=[TextContent(text="/test")])],
        session_id="sess-conformance",
    )
    async for _ in runtime.run(request):
        pass


asyncio.run(main())
