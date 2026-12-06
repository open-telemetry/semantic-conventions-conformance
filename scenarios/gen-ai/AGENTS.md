# GenAI implementation layout

This file covers implementation layout under `scenarios/gen-ai`. Read the
[GenAI scenario rules](../../.github/instructions/gen-ai-scenarios.instructions.md)
for workload, configuration, and coverage requirements.

## Implementation directories

- Name an implementation directory after the instrumentation that produces its
  telemetry. For an OpenTelemetry distribution, drop `instrumentation` and
  `genai`, as in `opentelemetry-openai`. Include the provider when the
  instrumentation reaches it through a wrapper, as in
  `opentelemetry-langchain-openai` for `langchain-openai`. Third-party suites
  use the project name, such as `openinference` or `openllmetry`. Libraries
  that emit their own telemetry use `native`.

- Pin third-party dependencies to exact versions in `pyproject.toml` and
  `package.json`.

- GenAI `.py`, `.js`, and `conformance.yaml` files have Apache-2.0 license
  headers.

## Python

- Shared Python workloads live in `<library>/scenarios/`. An implementation
  that calls the provider through a different client package keeps its own
  `scenarios/` beside `conformance.yaml`.

- Each Python implementation keeps its `pyproject.toml` beside
  `conformance.yaml` in `<library>/<instrumentation>/`.

- A Python implementation's `uv.lock` matches its `pyproject.toml`. The
  scenario runs with `--frozen`, so regenerate the lock with `uv lock` in the
  implementation directory when the manifest changes.

- A Python implementation uses zero-code instrumentation when its installed
  packages support it. When instrumentation needs setup in code, an entry
  program beside `conformance.yaml` configures it and imports the workload.

## JavaScript

- Each JavaScript library belongs to the npm workspace rooted at
  [`js/package.json`](js/package.json).

- The workspace's `package-lock.json` reflects the current dependencies of
  copied `file:` packages. Use
  [`otel-conformance-js relock`](../../tools/js/README.md#otel-conformance-js)
  to refresh their cached dependency trees.

- A JavaScript library's shared workloads are a workspace package in
  `<library>/scenarios/`.

- A shared JavaScript workload package is named
  `@otel-conformance/<library>-scenarios`.

- A shared JavaScript workload package depends only on its client SDK and
  the provider adapters it uses.

- Each JavaScript `<class>.js` workload exports one async function that makes
  the exchange.

- A shared JavaScript workload package keeps the client and request settings
  common to its classes in `common.js`.

- Each JavaScript implementation has a `<class>.js` entry program beside
  `conformance.yaml` for every class it runs.

- A JavaScript implementation runs each entry's matching workload through
  `runScenario` from the [scenario SDK](../../tools/js/scenario-sdk).

- A `native` JavaScript implementation registers its telemetry in `run.js`
  beside the entry programs, as in [`vercel-ai/native`](js/vercel-ai/native).
