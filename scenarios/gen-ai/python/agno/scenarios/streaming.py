# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: streamed Agno OpenAIChat inference."""

from agno.models.message import Message
from agno.models.openai import OpenAIChat

model = OpenAIChat(
    id="gpt-4o-mini",
    temperature=0.5,
    top_p=0.9,
    max_tokens=100,
    frequency_penalty=0.5,
    presence_penalty=0.2,
    seed=42,
    stop=["\n\n"],
)

for _ in model.response_stream(
    messages=[
        Message(role="system", content="You are a helpful assistant."),
        Message(
            role="user",
            content="Say this is a test [MOCK_USAGE_DETAILS] [MOCK_REASONING_CONTENT]",
        ),
    ]
):
    pass
