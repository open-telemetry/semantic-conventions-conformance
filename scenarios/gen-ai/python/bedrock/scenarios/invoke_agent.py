# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: Bedrock Agent Runtime invoke_agent."""

import boto3

response = boto3.client("bedrock-agent-runtime").invoke_agent(
    agentId="AGENT1234567",
    agentAliasId="ALIAS1234567",
    sessionId="conformance-session-1",
    inputText="What is the capital of France?",
    enableTrace=True,
)
for _ in response["completion"]:
    pass
