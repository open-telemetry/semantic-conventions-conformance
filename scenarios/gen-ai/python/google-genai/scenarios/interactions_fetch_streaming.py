# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: streamed google-genai interaction retrieval.

Calls ``client.interactions.get(..., stream=True)`` directly so the run
exercises a streaming ``fetch_response`` span without an inference call.
"""

from google import genai

client = genai.Client()

for _ in client.interactions.get("interaction-mock-001", stream=True):
    pass
