# JavaScript GenAI conformance scenarios

These scenarios use the [shared GenAI exchanges and class files](../README.md).
This directory is one npm workspace with a committed lockfile, using the
[Node launcher and SDK bootstrap](../../../tools/js/README.md).

Workloads stay in `<library>/scenarios/`; each implementation registers its
telemetry before loading a workload and flushes it before exiting.

## Running

Use Node 22.15.0 or newer with npm for any implementation. The launcher
installs the entire workspace from its lockfile before each run.

Install the shared runner and GenAI tools using the
[repository setup](../../../README.md). Then, from the repository root in
the same Python environment:

```sh
pip install -e tools/js
otel-conformance scenarios/gen-ai/js/beeai-framework/opentelemetry-beeai --report-only
otel-conformance scenarios/gen-ai/js/openai/opentelemetry-openai --report-only
otel-conformance scenarios/gen-ai/js/tanstack-ai/native --report-only
otel-conformance scenarios/gen-ai/js/vercel-ai/native --report-only
```

The BeeAI scenario pins `beeai-framework` to `0.1.13` because the pinned
`@opentelemetry/instrumentation-beeai` supports `>=0.1.9 <0.1.14`.
The OpenAI scenario uses SDK 6 because the pinned
`@opentelemetry/instrumentation-openai` does not support SDK 7.
TanStack AI's native middleware enables content capture programmatically in
`tanstack-ai/native/run.js`.
The Vercel AI SDK's native integration captures inputs and outputs by default.

Install the workspace and check formatting from the repository root:

```sh
npm --prefix scenarios/gen-ai/js ci
npm --prefix scenarios/gen-ai/js run format:check
```
