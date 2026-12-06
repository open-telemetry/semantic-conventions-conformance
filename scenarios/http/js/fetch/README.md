# Fetch HTTP conformance scenarios

Fetch is a browser API, so its scenario opens a headless browser through the
[shared browser runner](../../../../tools/js/README.md#browser-scenarios). See
the [JavaScript browser setup](../README.md#browser-setup) and
[run instructions](../README.md#running-one).

The page sends the contract request to its own origin, which proxies it to the
mock server unchanged, so a span keeps the contract's exact path and query
string. Spans export over OTLP/HTTP to the same origin and on to the runner's
bridge, and Fetch instrumentation ignores those exports.

Fetch ends a span only after the response and its resource timing arrive, so
the page waits up to 20 seconds for the span to be exported and reports how
many were if it times out.
