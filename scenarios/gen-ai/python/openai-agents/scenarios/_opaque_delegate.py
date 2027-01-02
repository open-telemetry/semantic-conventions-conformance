# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Result-only delegate using the mock endpoint inherited from the workload."""

import sys

from openai import OpenAI

response = OpenAI().responses.create(
    model="gpt-4o-mini",
    input=sys.argv[1],
    instructions="Return a search result.",
    max_output_tokens=100,
    temperature=0.5,
)
# The missing usage is deliberate at the boundary, not a mock response gap.
if response.usage is None:
    raise RuntimeError("The mock delegate did not receive usage")
print(response.output_text)
