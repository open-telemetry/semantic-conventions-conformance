---
applyTo: "scenarios/gen-ai/**"
---

# GenAI scenarios

## Workloads

- Each workload performs the exchange the
  [scenario contract](../../scenarios/gen-ai/README.md#the-scenario-contract)
  defines for its class. Use the client SDK's equivalents for the request
  settings and message roles it supports.

- Each GenAI scenario class has its own workload file.

- Each GenAI workload file is named after its scenario class.

- The [GenAI README](../../scenarios/gen-ai/README.md) lists every implemented
  scenario class.

- A workload does not work around missing or incorrect mock responses. The
  response fields and behavior it needs come from `tools/gen-ai/mock-server`. See the
  [mock server rules](gen-ai-mock-server.instructions.md) for changes there.

- `inference` and `streaming` requests include every sampling option that has a
  GenAI semantic convention attribute and that the client API accepts.

## Implementation configuration

- Each GenAI implementation measures only its own instrumentation.

- A Python implementation environment contains no other auto-discoverable
  instrumenter.

- A JavaScript implementation package declares no other instrumenter, even if
  other packages in the shared npm workspace declare their own instrumentation.

- `conformance.yaml` maps `${MOCK_SERVER_URL}` to a native base-URL environment
  variable that the SDK or wrapper reads without a URL argument. The workload
  reads and passes an injected URL only if no native setting works.

- An implementation measuring a separate instrumentation disables OpenTelemetry
  emitted by the client SDK. For example, set `ANTHROPIC_OPEN_TELEMETRY: "false"`
  when measuring a separate Anthropic instrumentation.

- A `native` implementation keeps the client SDK's own telemetry enabled.

## Coverage

- Enable GenAI content capture for the entire implementation directory, never
  per scenario. Use `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT` where
  the instrumentation reads it, or the implementation's own setting where one
  is needed. `data.json` combines coverage across the directory, so it can hide
  that some scenarios ran with capture off.

- GenAI configurations do not declare `expected_violations`.

- GenAI configurations do not declare span, metric, or event expectations. A
  span `match` with `type` and no `expect` is allowed only when reduction cannot
  classify the span otherwise.

- A classification-only span `match` has a nearby YAML comment explaining why
  reduction cannot classify the span without it.
