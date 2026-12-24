# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: openai Responses API fetch by id.

Retrieves a stored response directly so the run exercises the
``fetch_response`` span type without an inference call.
"""

from openai import OpenAI

OpenAI().responses.retrieve("resp-mock-001")
