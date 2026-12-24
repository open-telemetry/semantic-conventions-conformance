# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: openai Responses API server-side compaction.

Requests server-side context compaction so instrumentations can record
``gen_ai.conversation.compacted``.
"""

from openai import OpenAI

OpenAI().responses.create(
    model="gpt-4o-mini",
    instructions="You are a helpful assistant.",
    input="Summarize our prior conversation.",
    max_output_tokens=100,
    temperature=0.5,
    context_management=[{"type": "compaction", "compact_threshold": 1000}],
)
