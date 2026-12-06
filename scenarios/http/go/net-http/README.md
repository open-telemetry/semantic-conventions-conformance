# net/http conformance scenarios

The built-in Go HTTP client and server workloads are measured separately with
`otelhttp` or OBI. See the [Go build and run instructions](../README.md).

## Routes

`net/http`'s `ServeMux` takes the method and path template in the pattern itself:

```go
mux.Handle("GET /users/{userId}", http.HandlerFunc(httpserver.Answer))
```

`ServeMux` records the matched pattern on the request. In the
[recorded `otelhttp` run](otelhttp/server/data.json), that pattern appears in
server span names and the metrics' `http.route`, but not as `http.route` on
server spans.

## OBI client names

With the
[shared OBI configuration](../../../../tools/obi/README.md#configuration),
the `net/http` client spans omit `url.template` and use method-only names
(`GET` and `POST`).
