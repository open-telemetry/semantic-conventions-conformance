# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: DSPy LM structured JSON schema output."""

import dspy

lm = dspy.LM("openai/gpt-4o-mini", model_type="chat", cache=False)

lm(
    dspy.lm15.Request(
        model=lm.model,
        system="You are a helpful assistant.",
        messages=[
            dspy.lm15.Message(
                role="user",
                parts=[
                    dspy.lm15.TextPart(text="What is the weather in Seattle?")
                ],
            )
        ],
        config=dspy.lm15.Config(
            max_tokens=100,
            temperature=0.5,
            response_format={
                "type": "json_schema",
                "name": "forecast",
                "schema": {
                    "type": "object",
                    "properties": {
                        "location": {"type": "string"},
                        "temperature": {"type": "integer"},
                    },
                    "required": ["location", "temperature"],
                    "additionalProperties": False,
                },
            },
        ),
    )
)
