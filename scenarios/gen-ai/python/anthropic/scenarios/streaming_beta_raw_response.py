# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: a streamed anthropic beta message via ``with_raw_response``.

Same exchange as streaming_beta.py, deferring stream deserialization to
``parse()``.
"""

from anthropic import Anthropic

raw_response = Anthropic().beta.messages.with_raw_response.create(
    model="claude-sonnet-4-20250514",
    system="You are a helpful assistant.",
    messages=[{"role": "user", "content": "Say this is a test"}],
    max_tokens=100,
    stop_sequences=["\n\n"],
    service_tier="auto",
    stream=True,
    extra_body={"temperature": 0.5, "top_p": 0.9, "top_k": 10},
)
for _ in raw_response.parse():
    pass
