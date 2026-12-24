# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: streamed in-process Smolagents TransformersModel inference."""

import sys
from types import ModuleType, SimpleNamespace

from smolagents.models import TransformersModel

transformers = ModuleType("transformers")
transformers.StoppingCriteria = object
transformers.StoppingCriteriaList = list
sys.modules["transformers"] = transformers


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
model.kwargs = {
    "max_new_tokens": 100,
    "temperature": 0.5,
    "top_p": 0.9,
    "top_k": 40,
}
model.flatten_messages_as_text = True
model.apply_chat_template_kwargs = {}
model.tokenizer = SimpleNamespace(
    apply_chat_template=lambda messages, **_: _PromptTokens(prompt_ids),
    decode=lambda ids, **_: "This is a test.",
)
model.model = SimpleNamespace(
    device="cpu",
    generate=lambda **_: _PromptTokens(prompt_ids + generated_ids),
)
model.streamer = iter(["This is ", "a test."])

for _ in model.generate_stream(
    messages=[
        {
            "role": "system",
            "content": [
                {"type": "text", "text": "You are a helpful assistant."}
            ],
        },
        {
            "role": "user",
            "content": [{"type": "text", "text": "Say this is a test"}],
        },
    ],
    stop_sequences=["\n\n"],
):
    pass
