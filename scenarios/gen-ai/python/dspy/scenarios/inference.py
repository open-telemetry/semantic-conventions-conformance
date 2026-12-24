# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: direct DSPy LM chat inference."""

import dspy

lm = dspy.LM("openai/gpt-4o-mini", model_type="chat", cache=False)

lm(
    dspy.lm15.Request(
        model=lm.model,
        system="You are a helpful assistant.",
        messages=[
            dspy.lm15.Message(
                role="user",
                parts=[dspy.lm15.TextPart(text="Say this is a test")],
            )
        ],
        config=dspy.lm15.Config(
            max_tokens=100,
            temperature=0.5,
            top_p=0.9,
            frequency_penalty=0.5,
            presence_penalty=0.2,
            seed=42,
            stop=("\n\n",),
        ),
    )
)
