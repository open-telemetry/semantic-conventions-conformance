# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: streamed Bedrock InvokeModelWithResponseStream chat."""

import json

import boto3

response = boto3.client("bedrock-runtime").invoke_model_with_response_stream(
    modelId="anthropic.claude-3-5-haiku-20241022-v1:0",
    body=json.dumps(
        {
            "anthropic_version": "bedrock-2023-05-31",
            "system": "You are a helpful assistant.",
            "messages": [{"role": "user", "content": "Say this is a test"}],
            "max_tokens": 100,
            "temperature": 0.5,
            "top_p": 0.9,
            "top_k": 40,
            "stop_sequences": ["\n\n"],
        }
    ),
)
for _ in response["body"]:
    pass
