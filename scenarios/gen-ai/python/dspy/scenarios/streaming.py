# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: streamed DSPy LM chat inference."""

import dspy


class _StreamProgram(dspy.Module):
    def __init__(self, lm: dspy.LM) -> None:
        super().__init__()
        self.lm = lm

    def forward(self, request: dspy.lm15.Request) -> dspy.Prediction:
        response = self.lm(request)
        text = "".join(
            part.text
            for part in response.message.parts
            if isinstance(part, dspy.lm15.TextPart)
        )
        return dspy.Prediction(answer=text)


lm = dspy.LM("openai/gpt-4o-mini", model_type="chat", cache=False)

stream_fn = dspy.streamify(
    _StreamProgram(lm),
    is_async_program=False,
    async_streaming=False,
)
for _ in stream_fn(
    request=dspy.lm15.Request(
        model=lm.model,
        system="You are a helpful assistant.",
        messages=[
            dspy.lm15.Message(
                role="user",
                parts=[dspy.lm15.TextPart(text="Say this is a test")],
            ),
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
):
    pass
