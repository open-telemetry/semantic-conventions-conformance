---
applyTo: "scenarios/gen-ai/**"
---

# GenAI scenarios

These rules cover workloads and measurements under `scenarios/gen-ai`. See the
[scenario contract](../../scenarios/gen-ai/README.md#the-scenario-contract) for
the exchanges and [implementation layout](../../scenarios/gen-ai/AGENTS.md) for
language-specific rules.

## Workloads

- Each workload performs the exchange defined for its scenario class, using
  the client SDK's equivalents for the request settings and message roles it
  supports.

- Each GenAI scenario class has its own workload file.

- Each GenAI workload file is named after its scenario class.

- The [GenAI README](../../scenarios/gen-ai/README.md) lists every implemented
  scenario class.

- GenAI workloads do not import OpenTelemetry or name an instrumentation.

- GenAI workloads do not read their own configuration. A workload reads and
  passes the injected mock URL only if no native setting takes effect.

- A workload does not work around missing or incorrect mock responses. The
  provider blueprint in `tools/gen-ai/mock-server` supplies the response fields
  and behavior the workload needs. See the
  [mock server rules](gen-ai-mock-server.instructions.md) for changes there.

- `inference` and `streaming` requests include every sampling option that has a
  GenAI semantic convention attribute and that the client API accepts.

## Implementation configuration

- A Python implementation has its own environment with no other instrumentation
  installed, including instrumenters the environment discovers automatically.

- A JavaScript implementation package declares only its shared workload package,
  the scenario SDK, and the packages it uses to register its own instrumentation.
  For example, `vercel-ai/native` uses `ai` to register `@ai-sdk/otel`. Other
  implementation packages in the workspace may declare their own instrumentation.

- `conformance.yaml` maps `${MOCK_SERVER_URL}` to the SDK's or wrapper's native
  base-URL environment variable when available. The setting must take effect
  without a URL argument.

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

- A missing attribute in `data.json` is evidence of an instrumentation gap
  only when the workload exercises the corresponding behavior. Compare the
  report with the pinned registry and add any missing stimulus the SDK
  supports.
