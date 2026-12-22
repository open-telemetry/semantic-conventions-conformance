---
applyTo: "scenarios/**"
---

# Conformance scenarios

- Shared workloads exercise the library without selecting instrumentation or initializing OpenTelemetry. Any explicit setup belongs to the implementation-specific launcher or agent so the same workload can run unchanged under another implementation.

- Leave instrumentation options at their defaults unless needed to run the workload, activate the instrumentation under test, opt into a telemetry mode required by the scenario, or disable unrelated instrumentation that would otherwise run. Where an API requires a value that sets telemetry, such as a server name, pass its unset value, like `""`, so the scenario measures what the instrumentation derives.

- Scenario expectations don't assert `instrumentation_scope`. The semantic conventions don't define scope names or versions, so a pinned value only records an implementation choice. The repository's Weaver policies still check that each scope has a name and schema URL.

- When a package overrides a shared scenario expectation, add a comment beside the override
  stating what the shared contract expects, how the implementation differs, and what the
  override checks instead. Call out any check the override can no longer perform. One comment
  may cover several overrides when the same explanation applies.

- Keep telemetry configuration local to the components under test when possible. If the integration requires global configuration, or the scenario is testing global setup itself, run it in a dedicated process or page so unrelated code doesn't share that configuration.

- Skip defensive checks for conditions the runner or fixture already guarantees. Only assert attributes that verify the workload ran as intended or check a specific semantic convention requirement. Assert exact values only when the scenario determines them; otherwise use `{present: true}` if the attribute must be emitted.
