// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0

"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const { TracerProvider } = require("@opentelemetry/sdk-trace");
const { within } = require("../page");

/** Exercise the real provider and processor with a controlled OTLP exporter. */
function setup(t, results = [{ code: 0 }]) {
  let provider;
  let exported = 0;
  const events = [];
  const instrumentations = [];

  function register(tracerProvider) {
    assert.ok(tracerProvider instanceof TracerProvider);
    provider = tracerProvider;
    t.after(() => tracerProvider.shutdown());
    return () => events.push("cleanup");
  }

  class Exporter {
    export(_spans, callback) {
      callback(results[exported++]);
    }
    async forceFlush() {
      while (exported < results.length) {
        provider.getTracer("test").startSpan("late export").end();
      }
      events.push("flushed");
    }
    async shutdown() {}
  }

  const dependencies = {
    "@opentelemetry/exporter-trace-otlp-proto": {
      OTLPTraceExporter: Exporter,
    },
    "@opentelemetry/instrumentation": {
      registerInstrumentations(options) {
        assert.equal(options.instrumentations, instrumentations);
        events.push("registerInstrumentations");
        return register(options.tracerProvider);
      },
    },
    "./page": { exportUrl: () => "http://localhost/v1/traces", within },
  };
  const module = { exports: {} };
  const filename = path.resolve(__dirname, "../tracing.js");
  vm.compileFunction(fs.readFileSync(filename, "utf8"), ["require", "module"], {
    filename,
  })((name) => dependencies[name] ?? require(name), module);

  function workload() {
    provider.getTracer("test").startSpan("expected export").end();
    return "answered";
  }

  function run(options) {
    return module.exports.runWithTracing({
      instrumentations,
      expectedSpans: 1,
      workload,
      ...options,
    });
  }

  return { run, register, workload, events };
}

test("registers the supplied instrumentations by default", async (t) => {
  const { run, events } = setup(t);
  assert.equal(await run(), "answered");
  assert.deepEqual(events, ["registerInstrumentations", "flushed", "cleanup"]);
});

test("custom registration cleans up once after the workload and flush finish", async (t) => {
  const { run, register, workload, events } = setup(t);
  const result = await run({
    register,
    async workload() {
      const answer = workload();
      await new Promise((resolve) => setImmediate(resolve));
      events.push("workload finished");
      return answer;
    },
  });
  assert.equal(result, "answered");
  assert.deepEqual(events, ["workload finished", "flushed", "cleanup"]);
});

test("custom registration cleans up once when the workload throws", async (t) => {
  const { run, register, events } = setup(t);
  const failure = new Error("workload failed");
  await assert.rejects(
    run({
      register,
      workload() {
        throw failure;
      },
    }),
    failure,
  );
  assert.deepEqual(events, ["cleanup"]);
});

test("custom registration cleans up once when the flushed span count is wrong", async (t) => {
  const { run, register, events } = setup(t, [
    { code: 0 },
    { code: 0 },
    { code: 0 },
  ]);
  await assert.rejects(run({ register }), /exported 3 spans, expected 1/);
  assert.deepEqual(events, ["flushed", "cleanup"]);
});

test("rejects export failures after the expected count was reached", async (t) => {
  const failure = new Error("late OTLP failure");
  const { run } = setup(t, [{ code: 0 }, { code: 1, error: failure }]);
  await assert.rejects(run(), failure);
});

test("custom registration cleans up once when the first export fails", async (t) => {
  const failure = new Error("first OTLP failure");
  const { run, register, events } = setup(t, [{ code: 1, error: failure }]);
  await assert.rejects(run({ register }), failure);
  assert.deepEqual(events, ["cleanup"]);
});
