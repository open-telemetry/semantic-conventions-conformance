# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: google-genai Interactions API inference.

Exercises ``client.interactions.create`` with a system instruction, sampling
options, output format, and ``service_tier``.
"""

from google import genai

client = genai.Client()

client.interactions.create(
    model="gemini-2.5-flash",
    system_instruction="You are a helpful assistant.",
    input="Say this is a test",
    service_tier="flex",
    generation_config={
        "max_output_tokens": 100,
        "temperature": 0.5,
        "top_p": 0.9,
        "seed": 42,
        "stop_sequences": ["\n\n"],
    },
    response_format={"type": "text", "mime_type": "text/plain"},
)
