// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0

"use strict";

const {
  XhrInstrumentation,
} = require("@opentelemetry/browser-instrumentation/experimental/xhr");
const {
  BRIDGE_PATH,
  exposeScenario,
} = require("@otel-conformance/browser-runner/page");
const { runWithTracing } = require("@otel-conformance/browser-runner/tracing");
const { drive } = require("@otel-conformance/xml-http-request-scenarios");

exposeScenario(({ exchanges }) =>
  runWithTracing({
    register(provider) {
      const instrumentation = new XhrInstrumentation({
        ignoreUrls: [new RegExp(`${BRIDGE_PATH}/`)],
      });
      instrumentation.enable({ tracerProvider: provider });
      return () => {
        instrumentation.disable();
      };
    },
    expectedSpans: exchanges.filter((exchange) => !exchange.readiness).length,
    workload: () => drive(location.origin, exchanges),
  }),
);
