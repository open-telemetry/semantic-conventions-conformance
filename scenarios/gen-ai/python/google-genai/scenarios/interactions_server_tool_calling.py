# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: google-genai Interactions API hosted Google Search.

Google runs the search itself and returns ``google_search_call`` and
``google_search_result`` steps alongside the model output.
"""

from google import genai

client = genai.Client()

client.interactions.create(
    model="gemini-2.5-flash",
    system_instruction="You are a helpful assistant.",
    input="What is OpenTelemetry?",
    tools=[{"type": "google_search"}],
    generation_config={"max_output_tokens": 100, "temperature": 0.5},
)
