# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: a streamed legacy openai text completion.

Same request as text_completion.py, delivered as a stream and consumed to the
end so streaming timing metrics and final usage are recorded.
"""

from openai import OpenAI

stream = OpenAI().completions.create(
    model="gpt-3.5-turbo-instruct",
    prompt="Say this is a test",
    max_tokens=16,
    temperature=0.5,
    top_p=0.9,
    frequency_penalty=0.1,
    presence_penalty=0.2,
    stop=["\n\n"],
    seed=42,
    stream=True,
    stream_options={"include_usage": True},
)

for _ in stream:
    pass
