# Express HTTP conformance scenarios

This server workload is measured with OpenTelemetry Express instrumentation.
See the [JavaScript workspace setup and run instructions](../README.md).

The server declares its routes in Express's own routing API, because that
declaration is what an instrumentation reads `http.route` from:

```js
app.get("/health", answer);
app.get("/users/:userId", answer);
app.post("/items", answer);
app.get("/status/:code", answer);
```

Answering is a shared lookup by concrete method and path, so no scenario
restates a status or a response body.

Two instrumentations are registered rather than one:
`@opentelemetry/instrumentation-express` produces `http.route` and a span per
middleware and route handler, but not the server span they hang from - that is
`@opentelemetry/instrumentation-http`'s. The package is named for the one being
measured, and the other is an ordinary dependency of it.
