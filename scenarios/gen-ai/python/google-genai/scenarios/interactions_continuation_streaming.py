# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: streamed google-genai automatic continuation.

Same two-hop continuation exchange as interactions_continuation.py, streamed
to completion so streaming timing metrics are also recorded.
"""

from google import genai

client = genai.Client()

stream = client.interactions.create(
    model="gemini-2.5-flash",
    system_instruction="You are a helpful assistant.",
    input="What is OpenTelemetry? [MOCK_REQUIRES_CONTINUATION]",
    generation_config={"max_output_tokens": 100, "temperature": 0.5},
    stream=True,
)

for _ in stream:
    pass
