# ASP.NET Core HTTP conformance scenarios

This server workload is measured with OpenTelemetry ASP.NET Core
instrumentation. See the [.NET build and run instructions](../README.md).

The server declares its routes as ASP.NET Core minimal APIs, because that
declaration is what the instrumentation reports `http.route` from:

```csharp
app.MapGet("/users/{userId}", AnswerAsync);
```

A request to `/users/123` therefore records `/users/{userId}` as `http.route`.
The response still comes from a lookup of the concrete request in the shared
[contract](../../../../tools/http/test-client/contract.yaml).
