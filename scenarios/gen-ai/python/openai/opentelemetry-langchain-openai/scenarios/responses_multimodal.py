# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: OpenAI Responses API image input, through langchain.

Matches openai/scenarios/responses_multimodal.py using ``ChatOpenAI`` with
``use_responses_api=True``.
"""

from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI

# A 1x1 transparent PNG; nothing under test decodes it.
IMAGE = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk"
    "YPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
)

model = ChatOpenAI(
    model="gpt-4o-mini",
    max_tokens=100,
    temperature=0.5,
    use_responses_api=True,
)

model.invoke(
    [
        ("system", "You are a helpful assistant."),
        HumanMessage(
            content=[
                {"type": "input_text", "text": "What is in this image?"},
                {
                    "type": "input_image",
                    "image_url": f"data:image/png;base64,{IMAGE}",
                },
            ]
        ),
    ]
)
