# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: google-genai automatic continuation.

The mock stops the first hop with ``requires_continuation`` so the SDK resumes
it automatically from the continuation token in a second request.
"""

from google import genai

client = genai.Client()

client.interactions.create(
    model="gemini-2.5-flash",
    system_instruction="You are a helpful assistant.",
    input="What is OpenTelemetry? [MOCK_REQUIRES_CONTINUATION]",
    generation_config={"max_output_tokens": 100, "temperature": 0.5},
)
