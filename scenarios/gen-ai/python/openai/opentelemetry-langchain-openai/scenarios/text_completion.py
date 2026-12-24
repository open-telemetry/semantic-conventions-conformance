# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: OpenAI legacy text completion, through langchain.

Matches openai/scenarios/text_completion.py using ``langchain_openai.OpenAI``.
"""

from langchain_openai import OpenAI

OpenAI(
    model="gpt-3.5-turbo-instruct",
    max_tokens=16,
    temperature=0.5,
    top_p=0.9,
    frequency_penalty=0.1,
    presence_penalty=0.2,
    stop=["\n\n"],
    seed=42,
).invoke("Say this is a test")
