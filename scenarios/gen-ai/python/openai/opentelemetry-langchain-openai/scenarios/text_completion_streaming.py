# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: streamed OpenAI legacy text completion, through langchain.

Same request as text_completion.py, consumed to the end via ``.stream()``.
"""

from langchain_openai import OpenAI

llm = OpenAI(
    model="gpt-3.5-turbo-instruct",
    max_tokens=16,
    temperature=0.5,
    top_p=0.9,
    frequency_penalty=0.1,
    presence_penalty=0.2,
    stop=["\n\n"],
    seed=42,
)

for _ in llm.stream("Say this is a test"):
    pass
