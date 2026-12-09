# Python GenAI conformance scenarios

These workloads perform the [shared GenAI exchanges](../README.md) using Python
client SDKs and frameworks. Each implementation has its own `pyproject.toml`
and `uv.lock`, so its environment contains only the instrumentation under test.

## Running

Install uv and the [pinned Weaver release](../../../tools/runner/README.md),
then install the shared runner and GenAI tools from the repository root:

```sh
pip install -e tools/runner -e tools/gen-ai/mock-server -e tools/gen-ai/runner
otel-conformance scenarios/gen-ai/python/openai/opentelemetry-openai --report-only
```

The runner starts the mock LLM server declared in `conformance.yaml`. Each
workload command uses uv to run in its implementation's locked environment.
See the [runner guide](../../../tools/runner/README.md) for command options and
the [GenAI runner guide](../../../tools/gen-ai/runner/README.md) for running
with the runner's locked dependencies.
