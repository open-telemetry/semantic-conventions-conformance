# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: a streamed openai Responses API call.

Exercises ``responses.create(..., stream=True)`` and consumes the stream to
completion so streaming timing metrics and final usage are recorded.
"""

from openai import OpenAI

with OpenAI().responses.create(
    model="gpt-4o-mini",
    instructions="You are a helpful assistant.",
    input="Say this is a test",
    max_output_tokens=100,
    temperature=0.5,
    top_p=0.9,
    service_tier="default",
    stream=True,
) as stream:
    for _ in stream:
        pass
