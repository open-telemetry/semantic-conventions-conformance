// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0

"use strict";

const {
  BeeAIInstrumentation,
} = require("@opentelemetry/instrumentation-beeai");
const { runScenario } = require("@otel-conformance/scenario-sdk");

runScenario({ instrumentations: [new BeeAIInstrumentation()] }, () =>
  require("@otel-conformance/beeai-framework-scenarios/automatic_tool_calling")(),
);
