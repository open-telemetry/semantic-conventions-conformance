// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0

"use strict";

const { runScenario } = require("@otel-conformance/scenario-sdk");

module.exports = (workload) =>
  runScenario({}, async () => {
    const { trace, metrics } = require("@opentelemetry/api");
    const { otelMiddleware } = await import("@tanstack/ai/middlewares/otel");
    const middleware = otelMiddleware({
      tracer: trace.getTracer("@tanstack/ai"),
      meter: metrics.getMeter("@tanstack/ai"),
      captureContent: true,
    });
    await workload(middleware);
  });
