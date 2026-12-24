# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: in-process Smolagents VLLMModel structured output."""

import sys
from types import ModuleType, SimpleNamespace

from smolagents.models import VLLMModel

vllm = ModuleType("vllm")
sampling_params = ModuleType("vllm.sampling_params")
vllm.SamplingParams = lambda **kwargs: SimpleNamespace(**kwargs)
sampling_params.StructuredOutputsParams = lambda **kwargs: SimpleNamespace(
    **kwargs
)
vllm.sampling_params = sampling_params
sys.modules["vllm"] = vllm
sys.modules["vllm.sampling_params"] = sampling_params

completion = SimpleNamespace(
    prompt_token_ids=[1, 2, 3, 4],
    outputs=[
        SimpleNamespace(
            text='{"location": "Seattle", "temperature": 70}',
            token_ids=[5, 6, 7, 8],
        )
    ],
)

model = object.__new__(VLLMModel)
model.model_id = "Qwen/Qwen2.5-0.5B-Instruct"
model.kwargs = {}
model.flatten_messages_as_text = True
model._is_vlm = False
model.apply_chat_template_kwargs = {}
model.tokenizer = SimpleNamespace(
    apply_chat_template=lambda messages, **_: "prompt"
)
model.model = SimpleNamespace(generate=lambda *_, **__: [completion])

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
                {"type": "text", "text": "Return weather JSON for Seattle."}
            ],
        },
    ],
    response_format={
        "type": "json_schema",
        "json_schema": {
            "name": "forecast",
            "schema": {
                "type": "object",
                "properties": {
                    "location": {"type": "string"},
                    "temperature": {"type": "integer"},
                },
                "required": ["location", "temperature"],
            },
        },
    },
    max_tokens=100,
    temperature=0.5,
)
