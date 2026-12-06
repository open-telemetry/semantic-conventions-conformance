# JavaScript GenAI conformance scenarios

These scenarios use the [shared GenAI exchanges and class files](../README.md).
This directory is one npm workspace with a committed lockfile, using the
[Node launcher and SDK bootstrap](../../../tools/js/README.md).

Workloads stay in `<library>/scenarios/`; each implementation registers its
telemetry before loading a workload and flushes it before exiting. See the
[OpenAI implementation notes](openai/opentelemetry-openai/README.md) for SDK
compatibility and the [Vercel native notes](vercel-ai/native/README.md) for
content capture defaults.

## Running

Install the shared runner and GenAI tools using the
[repository setup](../../../README.md). Then, from the repository root in
the same Python environment:

```sh
pip install -e tools/js
otel-conformance scenarios/gen-ai/js/openai/opentelemetry-openai --report-only
otel-conformance scenarios/gen-ai/js/vercel-ai/native --report-only
```

The launcher installs the workspace from its lockfile before running a
scenario. Check formatting from the repository root with:

```sh
npm --prefix scenarios/gen-ai/js run format:check
```
