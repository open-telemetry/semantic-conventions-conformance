# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: openai Responses API multi-turn conversation.

Covers both Responses API conversation mechanisms: chaining turns via
``previous_response_id`` (``gen_ai.request.previous_response.id``) and passing
a conversation id (``gen_ai.conversation.id``).
"""

from openai import OpenAI

MODEL = "gpt-4o-mini"
client = OpenAI()

first = client.responses.create(
    model=MODEL,
    instructions="You are a helpful assistant.",
    input="Remember that my favorite color is blue.",
    max_output_tokens=100,
    temperature=0.5,
)

client.responses.create(
    model=MODEL,
    instructions="You are a helpful assistant.",
    input="What is my favorite color?",
    previous_response_id=first.id,
    max_output_tokens=100,
    temperature=0.5,
)

client.responses.create(
    model=MODEL,
    instructions="You are a helpful assistant.",
    input="Continue our conversation.",
    conversation="conv_mock_001",
    max_output_tokens=100,
    temperature=0.5,
)
