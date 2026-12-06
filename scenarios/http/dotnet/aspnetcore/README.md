# ASP.NET Core HTTP conformance scenarios

This server workload is measured with OpenTelemetry ASP.NET Core
instrumentation. See the [.NET build and run instructions](../README.md).

The server declares its routes as ASP.NET Core minimal APIs, because that
declaration is what the instrumentation reports `http.route` from:

```csharp
app.MapGet("/users/{userId}", AnswerAsync);
```

`/users/123` arrives, `GET /users/{userId}` is recorded. Answering is a lookup
of the concrete request in the shared
[contract](../../../../tools/http/test-client/contract.yaml), identical for
every framework, so a route here says only what its template is.
