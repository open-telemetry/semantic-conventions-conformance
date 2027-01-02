// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0

"use strict";

const {
  AnthropicInstrumentation,
} = require("@opentelemetry/instrumentation-anthropic");
const { runScenario } = require("@otel-conformance/scenario-sdk");

runScenario({ instrumentations: [new AnthropicInstrumentation()] }, () =>
  require("@otel-conformance/anthropic-scenarios/automatic_tool_calling")(),
);
