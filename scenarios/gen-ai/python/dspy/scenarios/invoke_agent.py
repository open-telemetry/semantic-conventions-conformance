# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: a single DSPy ReAct agent run without caller tools."""

import dspy

dspy.configure(
    lm=dspy.LM(
        "openai/gpt-4o-mini",
        temperature=0.5,
        max_tokens=100,
        cache=False,
    )
)

agent = dspy.ReAct("question -> answer", tools=[])
agent(question="Say this is a test")
