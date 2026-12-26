# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: QwenPaw runtime turn with multimodal inputs and rich output events."""

import asyncio
from collections.abc import AsyncGenerator
from types import SimpleNamespace
from unittest import mock

from agentscope.event import (
    AgentEvent,
    DataBlockDeltaEvent,
    DataBlockEndEvent,
    DataBlockStartEvent,
    TextBlockDeltaEvent,
    TextBlockEndEvent,
    TextBlockStartEvent,
    ThinkingBlockDeltaEvent,
    ThinkingBlockEndEvent,
    ThinkingBlockStartEvent,
    ToolCallDeltaEvent,
    ToolCallEndEvent,
    ToolCallStartEvent,
    ToolResultEndEvent,
    ToolResultStartEvent,
    ToolResultTextDeltaEvent,
)
from qwenpaw.runtime import runtime as runtime_module
from qwenpaw.runtime.hooks import HookRegistry
from qwenpaw.runtime.runtime import Runtime
from qwenpaw.runtime.slash_command_registry import SlashCommandRegistry
from qwenpaw.schemas import (
    AgentRequest,
    AudioContent,
    FileContent,
    ImageContent,
    Message,
    RefusalContent,
    Role,
    TextContent,
    VideoContent,
)


async def _reply_stream(*, inputs: object) -> AsyncGenerator[AgentEvent, None]:
    del inputs
    reply_id = "reply-1"
    events: list[AgentEvent] = [
        ThinkingBlockStartEvent(reply_id=reply_id, block_id="think-1"),
        ThinkingBlockDeltaEvent(
            reply_id=reply_id, block_id="think-1", delta="Thinking."
        ),
        ThinkingBlockEndEvent(reply_id=reply_id, block_id="think-1"),
        ToolCallStartEvent(
            reply_id=reply_id,
            tool_call_id="call-1",
            tool_call_name="get_weather",
        ),
        ToolCallDeltaEvent(
            reply_id=reply_id,
            tool_call_id="call-1",
            delta='{"city":"Paris"}',
        ),
        ToolCallEndEvent(reply_id=reply_id, tool_call_id="call-1"),
        ToolResultStartEvent(
            reply_id=reply_id,
            tool_call_id="call-1",
            tool_call_name="get_weather",
        ),
        ToolResultTextDeltaEvent(
            reply_id=reply_id, tool_call_id="call-1", delta="sunny"
        ),
        ToolResultEndEvent(
            reply_id=reply_id, tool_call_id="call-1", state="success"
        ),
        TextBlockStartEvent(reply_id=reply_id, block_id="text-1"),
        TextBlockDeltaEvent(
            reply_id=reply_id, block_id="text-1", delta="It is sunny."
        ),
        TextBlockEndEvent(
            reply_id=reply_id, block_id="text-1", text="It is sunny."
        ),
    ]
    for event in events:
        yield event
    for mime_type in ("image/png", "video/mp4", "audio/wav"):
        yield DataBlockStartEvent(
            reply_id=reply_id, block_id=mime_type, media_type=mime_type
        )
        yield DataBlockDeltaEvent(
            reply_id=reply_id,
            block_id=mime_type,
            media_type=mime_type,
            data="YWJj",
        )
        yield DataBlockEndEvent(reply_id=reply_id, block_id=mime_type)


async def main() -> None:
    # Runtime only requires workspace metadata and plugin registries; using a
    # minimal workspace object and patching AgentBuilder avoids on-disk
    # workspace and provider configuration while exercising the real Runtime
    # event-stream encoding path.
    workspace = SimpleNamespace(
        agent_id="conformance-agent",
        workspace_dir=None,
        _config=SimpleNamespace(name="Friday"),
        plugins=SimpleNamespace(
            hook_registry=HookRegistry(),
            slash_command_registry=SlashCommandRegistry(),
            modes=[],
        ),
    )
    runtime = Runtime(workspace=workspace, app_services=None)
    request = AgentRequest(
        input=[
            Message(
                role=Role.ASSISTANT,
                content=[RefusalContent(refusal="I cannot help with that.")],
            ),
            Message(
                role=Role.USER,
                content=[
                    TextContent(text="Describe these items."),
                    ImageContent(
                        image_url="https://example.invalid/image.png"
                    ),
                    VideoContent(
                        video_url="https://example.invalid/video.mp4"
                    ),
                    FileContent(file_url="https://example.invalid/file.pdf"),
                    AudioContent(data="https://example.invalid/audio.wav"),
                    ImageContent(image_url="data:image/png;base64,YWJj"),
                    VideoContent(video_url="data:video/mp4;base64,YWJj"),
                    FileContent(file_url="data:application/pdf;base64,YWJj"),
                    AudioContent(data="YWJj", format="wav"),
                ],
            ),
        ],
        session_id="sess-conformance",
    )
    agent = SimpleNamespace(reply_stream=_reply_stream, close=mock.AsyncMock())
    with (
        mock.patch.object(
            runtime_module.AgentBuilder,
            "build",
            mock.AsyncMock(return_value=agent),
        ),
        mock.patch.object(
            runtime_module,
            "record_agent_activity",
            mock.AsyncMock(),
        ),
    ):
        async for _ in runtime.run(request):
            pass


asyncio.run(main())
