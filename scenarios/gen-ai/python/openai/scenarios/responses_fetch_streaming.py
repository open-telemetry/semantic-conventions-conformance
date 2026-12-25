# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: openai Responses API streaming fetch.

Resumes a canned background response stream via
``responses.retrieve(..., stream=True, starting_after=...)`` so the run
exercises a streaming ``fetch_response`` span without an inference call.
"""

from openai import OpenAI

with OpenAI().responses.retrieve(
    "resp-stream-001",
    stream=True,
    starting_after=1,
) as stream:
    for _ in stream:
        pass
