# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: google-genai interaction retrieval.

Calls ``client.interactions.get()`` directly so the run exercises
``fetch_response`` without an inference call.
"""

from google import genai

client = genai.Client()

client.interactions.get("interaction-mock-001")
