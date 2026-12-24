# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: in-process Smolagents TransformersModel tool calling."""

from types import SimpleNamespace

from smolagents.models import ChatMessage, MessageRole, TransformersModel
from smolagents.tools import Tool


class GetWeatherTool(Tool):
    name = "get_current_weather"
    description = "Get the current weather in a given location."
    inputs = {
        "location": {
            "type": "string",
            "description": "The city and state, e.g. Boston, MA",
        }
    }
    output_type = "string"

    def forward(self, location: str) -> str:
        return f"70 degrees and sunny in {location}"


class _PromptTokens:
    def __init__(self, ids: list[int]) -> None:
        self.ids = ids

    @property
    def shape(self) -> tuple[int, int]:
        return (1, len(self.ids))

    def to(self, _device: object) -> "_PromptTokens":
        return self

    def __getitem__(self, key: tuple[int, slice]) -> list[int]:
        _, columns = key
        return self.ids[columns]


prompt_ids = [1, 2, 3, 4]
generated_ids = [5, 6]
replies = iter(
    [
        '{"name": "get_current_weather", "arguments": {"location": "Seattle"}}',
        "70 degrees and sunny in Seattle.",
    ]
)

model = object.__new__(TransformersModel)
model.model_id = "HuggingFaceTB/SmolLM2-135M-Instruct"
model.kwargs = {"max_new_tokens": 100, "temperature": 0.5}
model.flatten_messages_as_text = True
model.apply_chat_template_kwargs = {}
model.tokenizer = SimpleNamespace(
    apply_chat_template=lambda messages, **_: _PromptTokens(prompt_ids),
    decode=lambda ids, **_: next(replies),
)
model.model = SimpleNamespace(
    device="cpu",
    generate=lambda **_: _PromptTokens(prompt_ids + generated_ids),
)

weather_tool = GetWeatherTool()
messages: list[ChatMessage | dict[str, object]] = [
    {
        "role": "system",
        "content": [{"type": "text", "text": "You are a helpful assistant."}],
    },
    {
        "role": "user",
        "content": [
            {"type": "text", "text": "What's the weather in Seattle today?"}
        ],
    },
]

first = model.generate(messages=messages, tools_to_call_from=[weather_tool])
messages.append(
    ChatMessage(
        role=MessageRole.TOOL_CALL,
        content=[{"type": "text", "text": f"Calling tools:\n{first.content}"}],
    )
)
messages.append(
    ChatMessage(
        role=MessageRole.TOOL_RESPONSE,
        content=[
            {
                "type": "text",
                "text": "Call id: call_1\nObservation: 70 degrees and sunny in Seattle",
            }
        ],
    )
)
model.generate(messages=messages, tools_to_call_from=[weather_tool])
