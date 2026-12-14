---
applyTo: "scenarios/gen-ai/**"
---

# GenAI scenarios

## Workloads

- Each GenAI workload performs the exchange defined for its scenario class, using the client
  SDK's equivalents for the documented request settings and message roles it supports.
  For workloads that call a model, use only features the provider endpoint and model support,
  even if the mock accepts more.

- Each GenAI scenario class has its own workload file.

- Each GenAI workload file is named after its scenario class.

- Every implemented GenAI scenario class is listed in `scenarios/gen-ai/README.md`.

- Rows for Python LLM clients and agent frameworks in `scenarios/gen-ai/README.md` name
  any `openinference` or `openllmetry` suite not measured and say why when known.

- GenAI workloads get the response fields and behavior they depend on from `tools/gen-ai/mock-server`, without working around missing or incorrect mock responses.

- A manual tool-calling workload fails if the first turn does not return a tool call with
  the data needed to execute it and send back its result. Don't skip the tool turn or
  invent missing call details.

- `inference` and `streaming` requests include each sampling option with a GenAI semantic convention attribute if the client API accepts it, and omit it otherwise. Use the SDK's parameter names.

- GenAI configurations map `${MOCK_SERVER_URL}` to a native base-URL environment variable
  that takes effect when the workload omits the URL argument, whether the SDK or a wrapper
  reads it. If the library's default client honors that setting, don't replace the client
  just to reach the mock. The workload reads and passes an injected URL itself only if no
  native setting works.

## Instrumentation environments

- Each GenAI implementation measures only its own instrumentation. A Python implementation environment must not contain another auto-discoverable instrumenter, and a JavaScript implementation package must not declare another instrumenter even though it shares an npm workspace.

- When a GenAI client SDK emits its own OpenTelemetry, disable that telemetry in environments measuring a separate instrumentation. For example, set `ANTHROPIC_OPEN_TELEMETRY: "false"` when measuring a separate Anthropic instrumentation.

- Keep a GenAI client SDK's telemetry enabled in the `native` environment that measures it.

- Enable GenAI content capture for the entire implementation directory, never per scenario. Use `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT` where the instrumentation reads it, or the implementation's own setting where one is needed. Because `data.json` combines coverage across the directory, mixed capture modes can hide that some scenarios ran with capture off.

## Findings and span classification

- GenAI configurations do not declare `expected_violations`.

- GenAI configurations do not declare span, metric, or event expectations. A span `match` with `type` and no `expect` is allowed only when reduction cannot classify the span otherwise.

- A span `match` used only for classification has a nearby YAML comment explaining why reduction cannot classify the span without it.
