---
applyTo: "scenarios/**"
---

# Conformance scenarios

- Shared workloads exercise the library without selecting instrumentation or initializing OpenTelemetry. Any explicit setup belongs to the implementation-specific launcher or agent so the same workload can run unchanged under another implementation.

- Java-agent scenarios for a library use the agent's default instrumentation enablement and measure what it emits for that library. Do not isolate instrumentation modules or require a particular module's scope unless the scenario explicitly tests that module or a non-default configuration. Domain-only telemetry filters and explicit semantic-convention version choices are not module isolation.

- Keep telemetry configuration local to the components under test when possible. If the integration requires global configuration, or the scenario is testing global setup itself, run it in a dedicated process or page so unrelated code doesn't share that configuration.

- Skip defensive checks for conditions the runner or fixture already guarantees. Keep checks that verify the workload ran as intended.
