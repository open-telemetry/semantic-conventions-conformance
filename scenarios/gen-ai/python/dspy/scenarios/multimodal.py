# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: DSPy LM multimodal inputs over the Responses API."""

import dspy

lm = dspy.LM("openai/gpt-4o", model_type="responses", cache=False)

lm(
    dspy.lm15.Request(
        model=lm.model,
        system="You are a helpful assistant.",
        messages=[
            dspy.lm15.Message(
                role="user",
                parts=[
                    dspy.lm15.TextPart(text="Describe these media items."),
                    dspy.lm15.ImagePart(
                        url="https://example.com/photo.jpg",
                        media_type="image/jpeg",
                    ),
                    dspy.lm15.AudioPart(
                        data="aGVsbG8=",
                        media_type="audio/wav",
                    ),
                ],
            ),
        ],
        config=dspy.lm15.Config(max_tokens=100, temperature=0.5),
    )
)
