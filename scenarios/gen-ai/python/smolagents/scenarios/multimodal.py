# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: in-process Smolagents TransformersModel VLM multimodal input."""

from types import SimpleNamespace

from PIL import Image
from smolagents.models import TransformersModel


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

model = object.__new__(TransformersModel)
model.model_id = "HuggingFaceTB/SmolLM2-135M-Instruct"
model.kwargs = {"max_new_tokens": 100, "temperature": 0.5}
model.flatten_messages_as_text = False
model.apply_chat_template_kwargs = {}
tokenizer = SimpleNamespace(decode=lambda ids, **_: "Two small images.")
model.processor = SimpleNamespace(
    tokenizer=tokenizer,
    apply_chat_template=lambda messages, **_: _PromptTokens(prompt_ids),
    decode=lambda ids, **_: "Two small images.",
)
model.model = SimpleNamespace(
    device="cpu",
    generate=lambda **_: _PromptTokens(prompt_ids + generated_ids),
)

model.generate(
    messages=[
        {
            "role": "system",
            "content": [
                {"type": "text", "text": "You are a helpful assistant."}
            ],
        },
        {
            "role": "user",
            "content": [
                {"type": "text", "text": "What is in these images?"},
                {"type": "image", "image": Image.new("RGB", (1, 1), "red")},
                {
                    "type": "image_url",
                    "image_url": {"url": "https://example.com/photo.jpg"},
                },
            ],
        },
    ]
)
