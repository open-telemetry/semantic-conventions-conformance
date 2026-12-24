# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: a plain anthropic beta message.

Same exchange as inference.py, sent through ``client.beta.messages.create``.
"""

from anthropic import Anthropic

Anthropic().beta.messages.create(
    model="claude-sonnet-4-20250514",
    system="You are a helpful assistant.",
    messages=[{"role": "user", "content": "Say this is a test"}],
    max_tokens=100,
    stop_sequences=["\n\n"],
    service_tier="auto",
    extra_body={"temperature": 0.5, "top_p": 0.9, "top_k": 10},
)
