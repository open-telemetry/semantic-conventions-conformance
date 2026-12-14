# Python GenAI conformance scenarios

These workloads perform the [shared GenAI exchanges](../README.md) using Python
client SDKs and frameworks. Each implementation has its own `pyproject.toml`
and `uv.lock`, so its environment contains only the instrumentation under test.

## Running

Install uv and the [pinned Weaver release](../../../tools/runner/README.md)
and make sure both are on `PATH`. From the repository root:

```sh
uv run --locked --project tools/gen-ai/runner \
  otel-conformance scenarios/gen-ai/python/openai/opentelemetry-openai --report-only
```

The locked runner environment includes the mock LLM server. The runner starts
it for the workload, so no provider API key is needed. Each implementation
runs in its own locked uv environment.

If uv tries to build a native dependency from source, check the selected
Python version and wheel availability for the locked dependency, which may
be transitive. If the dependency has wheels for an older supported Python
but not the CI version, set a `requires-python` upper bound in the
implementation's `pyproject.toml` and regenerate `uv.lock`.
