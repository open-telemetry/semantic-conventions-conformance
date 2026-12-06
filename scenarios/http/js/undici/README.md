# undici HTTP conformance scenarios

This client workload is measured with OpenTelemetry undici instrumentation.
See the [JavaScript workspace setup and run instructions](../README.md).

undici does not go through Node's `http` module, so its client spans come from
`@opentelemetry/instrumentation-undici` alone. The requests go through
`undici.request`, which reports every status rather than throwing on 4xx and
5xx: the contract's failing statuses are traffic to be measured like any other.
