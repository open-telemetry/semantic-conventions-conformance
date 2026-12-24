# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: a streamed anthropic beta message.

Same request as inference_beta.py, delivered as a stream via
``client.beta.messages.stream`` and consumed to the end.
"""

from anthropic import Anthropic

with Anthropic().beta.messages.stream(
    model="claude-sonnet-4-20250514",
    system="You are a helpful assistant.",
    messages=[{"role": "user", "content": "Say this is a test"}],
    max_tokens=100,
    stop_sequences=["\n\n"],
    service_tier="auto",
    extra_body={"temperature": 0.5, "top_p": 0.9, "top_k": 10},
) as stream:
    for _ in stream:
        pass
