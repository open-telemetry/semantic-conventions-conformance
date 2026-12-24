# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: openai Responses API image input.

Sends an inline base64 image via ``input_image`` so instrumentations can
record a registry-valid image blob part on Responses API spans.
"""

from openai import OpenAI

# A 1x1 transparent PNG; nothing under test decodes it.
IMAGE = (
    "data:image/png;base64,"
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk"
    "YPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
)

OpenAI().responses.create(
    model="gpt-4o-mini",
    instructions="You are a helpful assistant.",
    input=[
        {
            "role": "user",
            "content": [
                {"type": "input_text", "text": "What is in this image?"},
                {"type": "input_image", "image_url": IMAGE},
            ],
        }
    ],
    max_output_tokens=100,
    temperature=0.5,
)
