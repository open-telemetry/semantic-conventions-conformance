# Servlet HTTP conformance scenarios

The Servlet server workload is measured with the Java agent or explicit
library instrumentation. See the [Java build and run instructions](../README.md).

`servlet` has no `obi` package: OBI's Java agent injection can deadlock the
servlet scenario at startup
([open-telemetry/opentelemetry-ebpf-instrumentation#4244](https://github.com/open-telemetry/opentelemetry-ebpf-instrumentation/issues/4244)).
