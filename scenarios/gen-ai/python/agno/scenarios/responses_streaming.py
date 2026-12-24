# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: streamed Agno OpenAIResponses inference."""

from agno.models.message import Message
from agno.models.openai.responses import OpenAIResponses

model = OpenAIResponses(
    id="gpt-4o-mini", temperature=0.5, max_output_tokens=100
)
for _ in model.response_stream(
    messages=[
        Message(role="system", content="You are a helpful assistant."),
        Message(role="user", content="Say this is a test"),
    ]
):
    pass
