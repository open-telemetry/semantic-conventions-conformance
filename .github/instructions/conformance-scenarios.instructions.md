---
applyTo: "scenarios/**"
---

# Conformance scenarios

- Shared workloads exercise the library without selecting instrumentation or initializing OpenTelemetry. Any explicit setup belongs to the implementation-specific launcher or agent so the same workload can run unchanged under another implementation.

- Leave instrumentation options at their defaults unless the workload can't run without them. Where an API requires a value that sets telemetry, such as a server name, pass its unset value, like `""`, so the scenario measures what the instrumentation derives.

- Java-agent scenarios don't pin `instrumentation_scope`. Under the agent's defaults, which module emits the telemetry is up to the agent.

- Keep telemetry configuration local to the components under test when possible. If the integration requires global configuration, or the scenario is testing global setup itself, run it in a dedicated process or page so unrelated code doesn't share that configuration.

- Skip defensive checks for conditions the runner or fixture already guarantees. Keep checks that verify the workload ran as intended.

- A scenario waiting for server readiness or for a driver stop signal fails if the
  serving task exits early. Report the server's error, or an unexpected clean exit,
  rather than waiting for a timeout.

- If telemetry shutdown or flushing fails after the workload has already failed,
  preserve the workload error in the reported failure.
