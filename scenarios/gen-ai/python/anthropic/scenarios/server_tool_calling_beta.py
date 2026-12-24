# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: an anthropic beta message with hosted web search.

Same exchange as server_tool_calling.py, sent through
``client.beta.messages.create``.
"""

from anthropic import Anthropic

Anthropic().beta.messages.create(
    model="claude-sonnet-4-20250514",
    system="You are a helpful assistant.",
    messages=[{"role": "user", "content": "What is OpenTelemetry?"}],
    tools=[
        {"type": "web_search_20250305", "name": "web_search", "max_uses": 1}
    ],
    max_tokens=100,
    extra_body={"temperature": 0.5},
)
