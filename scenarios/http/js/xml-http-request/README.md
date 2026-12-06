# XMLHttpRequest HTTP conformance scenarios

The XMLHttpRequest scenario uses the shared browser runner and HTTP contract,
but drives it with the browser's `XMLHttpRequest` API. See the
[JavaScript browser setup](../README.md#browser-setup) and
[run instructions](../README.md#running-one).

Its workload contains only request and response handling; telemetry
configuration belongs to the instrumentation package. The exporter endpoint
is excluded from instrumentation so the resulting signal contains only
contract client spans.
