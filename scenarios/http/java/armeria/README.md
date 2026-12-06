# Armeria HTTP conformance scenarios

The Java agent and explicit library instrumentation each measure the same
Armeria workloads in separate client and server packages. OBI measures only
the server. The `conformance.yaml` for each package selects its Gradle launch
project, such as `armeria:opentelemetry-javaagent` for the agent packages.

See the [Java build and run instructions](../README.md#running-one) for setup
and the [HTTP run examples](../../README.md#running-one) for package paths.

When troubleshooting telemetry, check which package was run. The agent
packages attach the Java agent, the library packages install Armeria's
OpenTelemetry decorators, and the `obi` package waits for
[`otel-conformance-obi`](../../../../tools/obi) to instrument it externally.
