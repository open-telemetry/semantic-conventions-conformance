# .NET HTTP conformance scenarios

The ASP.NET Core server scenario measures built-in telemetry. The
`System.Net.Http.HttpClient` client scenario uses
`OpenTelemetry.Instrumentation.Http`.

```text
aspnetcore/scenarios/                    what the server does, no OTel
aspnetcore/opentelemetry-aspnetcore/     the launcher, and server/
httpclient/scenarios/                    what the client does, no OTel
httpclient/opentelemetry-http/           the launcher, and client/
```

[`http-dotnet-conformance.slnx`](http-dotnet-conformance.slnx) is the build
root. It lists the shared projects under [`tools/`](../../../tools) alongside
these four rather than restating them, so `dotnet build` here compiles every
project a .NET HTTP scenario depends on, including both tooling test projects.

## Building and testing

Run these commands from this directory:

```sh
dotnet build http-dotnet-conformance.slnx
dotnet test --solution http-dotnet-conformance.slnx --no-build
```

## What the launchers add

The client launcher registers its instrumentation package:

```csharp
using var sdk = ScenarioSdk.Initialize(
    tracing => tracing.AddHttpClientInstrumentation(),
    metrics => metrics.AddHttpClientInstrumentation());
```

The server launcher subscribes directly to the ASP.NET Core source and meter
that emit HTTP server telemetry:

```csharp
using var sdk = ScenarioSdk.Initialize(
    tracing => tracing.AddSource("Microsoft.AspNetCore"),
    metrics => metrics.AddMeter("Microsoft.AspNetCore.Hosting"));
```

Initialize the SDK in the launcher before starting the workload. Keep
instrumentation packages out of the shared workload projects.

## Versions

[`Directory.Packages.props`](Directory.Packages.props) pins the instrumentation
release the client measures. The server has no instrumentation package to pin.
[`tools/dotnet`](../../../tools/dotnet) pins the OpenTelemetry SDK both use.

[`global.json`](global.json) pins the .NET SDK that builds all of it. `dotnet`
reads it from the working directory upward rather than from a project's path,
so it holds for a scenario run and for `dotnet build` here, and a build started
from outside this directory does not see it.

## Running one

Install the [.NET SDK pinned in `global.json`](global.json) and the
[pinned Weaver release](../../../tools/runner/README.md). From the repository
root, install the runner and .NET support, then run a package:

```sh
pip install -e tools/runner -e tools/http/runner -e tools/http/mock-server \
  -e tools/http/test-client/python -e tools/dotnet
otel-conformance scenarios/http/dotnet/aspnetcore/opentelemetry-aspnetcore/server
otel-conformance scenarios/http/dotnet/httpclient/opentelemetry-http/client
```

`otel-conformance-dotnet build` publishes the enclosing project under
`artifacts/scenario-runtime/`. `otel-conformance-dotnet run` starts the
published scenario directly, without restoring or compiling it during
measurement. Neither launcher command needs a project, build configuration,
or assembly path in `conformance.yaml`. See [`tools/dotnet`](../../../tools/dotnet).
