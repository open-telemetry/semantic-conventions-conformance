# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: Bedrock InvokeModel embeddings."""

import json

import boto3

response = boto3.client("bedrock-runtime").invoke_model(
    modelId="amazon.titan-embed-text-v2:0",
    body=json.dumps(
        {
            "inputText": "The quick brown fox jumps over the lazy dog",
            "dimensions": 512,
            "embeddingTypes": ["float"],
        }
    ),
)
response["body"].read()
