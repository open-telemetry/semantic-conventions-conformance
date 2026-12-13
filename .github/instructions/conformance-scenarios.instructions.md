---
applyTo: "scenarios/**"
---

# Conformance scenarios

- Shared workloads exercise the library without selecting instrumentation or initializing OpenTelemetry. Any explicit setup belongs to the implementation-specific launcher or agent so the same workload can run unchanged under another implementation.

- Java-agent library scenarios leave instrumentation for the library and its underlying stack at the agent defaults. Check what the agent emits without requiring a particular instrumentation scope.

- Keep telemetry configuration local to the components under test when possible. If the integration requires global configuration, or the scenario is testing global setup itself, run it in a dedicated process or page so unrelated code doesn't share that configuration.

- Skip defensive checks for conditions the runner or fixture already guarantees. Keep checks that verify the workload ran as intended.
