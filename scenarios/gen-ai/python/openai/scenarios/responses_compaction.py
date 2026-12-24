# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: openai Responses API server-side compaction.

Requests server-side context compaction so instrumentations can record
``gen_ai.conversation.compacted``.
"""

from openai import OpenAI

# The API only compacts once the input crosses compact_threshold.
COMPACTION_TRIGGER_INPUT = (
    "Remember this sentence for later. " * 400 + "Now say this is a test."
)

OpenAI().responses.create(
    model="gpt-4o-mini",
    instructions="You are a helpful assistant.",
    input=COMPACTION_TRIGGER_INPUT,
    max_output_tokens=100,
    temperature=0.5,
    context_management=[{"type": "compaction", "compact_threshold": 1000}],
)
