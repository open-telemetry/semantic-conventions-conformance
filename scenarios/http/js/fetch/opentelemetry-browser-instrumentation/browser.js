// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0

"use strict";

const { trace } = require("@opentelemetry/api");
const {
  FetchInstrumentation,
} = require("@opentelemetry/browser-instrumentation/experimental/fetch");
const {
  BRIDGE_PATH,
  exposeScenario,
} = require("@otel-conformance/browser-runner/page");
const { runWithTracing } = require("@otel-conformance/browser-runner/tracing");
const { drive } = require("@otel-conformance/fetch-scenarios");

exposeScenario(({ exchanges }) =>
  runWithTracing({
    register(provider) {
      trace.setGlobalTracerProvider(provider);
      const instrumentation = new FetchInstrumentation({
        ignoreUrls: [new RegExp(`${BRIDGE_PATH}/`)],
      });
      instrumentation.enable();
      return () => {
        instrumentation.disable();
        trace.disable();
      };
    },
    expectedSpans: exchanges.filter((exchange) => !exchange.readiness).length,
    workload: () => drive(location.origin, exchanges),
  }),
);
