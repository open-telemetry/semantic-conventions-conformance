# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: google-genai streaming managed-agent interaction.

Calls ``client.interactions.create(agent=..., background=True, stream=True)``
so instrumentations emit a remote ``invoke_agent`` span and duration metric.
"""

from google import genai

client = genai.Client()

stream = client.interactions.create(
    agent="deep-research-preview-04-2026",
    input="What is the capital of France? Reply in one sentence.",
    background=True,
    stream=True,
)

for _ in stream:
    pass
