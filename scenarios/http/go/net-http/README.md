# net/http conformance scenarios

The built-in Go HTTP client and server workloads are measured separately with
`otelhttp` or OBI. See the [Go build and run instructions](../README.md).

## Routes

`net/http`'s `ServeMux` takes the method and path template in the pattern itself:

```go
mux.Handle("GET /users/{userId}", http.HandlerFunc(httpserver.Answer))
```

Nothing is attached per route. `ServeMux` records the pattern it matched on the
request. After the handler returns, `otelhttp` v0.70.0 uses that pattern for the
server span name and the metrics' `http.route`. It does not add `http.route` to
the server span: it records the span's request attributes before the mux
matches, and what it adds to the span afterwards is the status and the body
sizes.

## OBI client names

With the
[shared OBI configuration](../../../../tools/obi/README.md#configuration),
the `net/http` client spans omit `url.template` and use method-only names
(`GET` and `POST`).
