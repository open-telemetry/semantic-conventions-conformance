# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: openai Responses API structured output.

Uses ``responses.parse(..., text_format=...)`` with a Pydantic model so
instrumentations record ``gen_ai.output.type`` on the Responses parse path.
"""

from typing import Literal

from openai import OpenAI
from pydantic import BaseModel


class Forecast(BaseModel):
    location: str
    temperature: int
    conditions: Literal["sunny", "cloudy", "rainy"]


OpenAI().responses.parse(
    model="gpt-4o-mini",
    instructions="You are a helpful assistant.",
    input="What is the weather in Seattle?",
    text_format=Forecast,
    max_output_tokens=100,
    temperature=0.5,
)
