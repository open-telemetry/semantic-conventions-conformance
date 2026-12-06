# Go conformance scenarios

Everything a Go scenario shares: the support every scenario needs whatever
domain it measures, and the command that builds and runs one.

```text
scenarios/<domain>/go/    a domain's Go module — the scenarios and their pins
tools/go/scenario/        what a scenario needs before any telemetry
tools/go/scenariomain/    the process lifecycle for an instrumented scenario
tools/go/scenariosdk/     the SDK a library-instrumentation scenario owns
tools/go/src/             `otel-conformance-go`, the launcher
tools/go/tests/           the launcher's tests
```

## A module per domain

A domain's Go scenarios are one module, rooted at its own `scenarios/<domain>/go`
— today only [`scenarios/http/go`](../../scenarios/http/go). That module pins
the instrumentation versions its scenarios are measured at, and reaches the
projects here through `replace` directives, so nothing under `tools/` has to be
published before a scenario can use it.

One module for a whole domain rather than one per scenario: Go links only what
a binary imports, so two instrumentations sharing a module do not end up in
each other's builds.

## What a scenario shares

Use [`scenario/`](scenario) in shared workloads and launchers that run without
an SDK. It provides the runner's environment and the driver's shutdown protocol
(`Serve`), without adding OpenTelemetry or gRPC dependencies. For OBI, use
`Run` or `RunServer` to wait at the gate before the workload starts. From an
OBI scenario directory, run `go list -deps .` to check for accidental SDK
imports: the list should include no `scenariomain`, `scenariosdk`, or
`go.opentelemetry.io` package.

For explicit library instrumentation, use [`scenariomain/`](scenariomain) in
the scenario's entry point, not the shared workload. It uses
[`scenariosdk/`](scenariosdk) to configure global providers and OTLP export
over gRPC, and flushes before exit. It also handles the driver's
standard-input shutdown protocol for servers and reports fatal command errors.

## `otel-conformance-go`

Builds and runs a Go conformance scenario, so no `conformance.yaml` restates
how Go is built.

```yaml
setup: otel-conformance-go build

scenarios:
  server:
    run: otel-http-drive --serve otel-conformance-go run
```

Neither subcommand takes a package: a Go scenario's package *is* its directory,
and the runner runs both phases there.

`build` compiles into `build/` beside the scenario, ahead of the measured run,
so no toolchain is on the clock. `run` executes the result by absolute path,
which is what the launcher is for: Windows resolves a relative command against
the calling process's directory rather than the working directory it is given,
and needs an `.exe` suffix that no other platform wants. A scenario file naming
the binary itself would only run on the platform it was written on.

`relock` is for maintainers, not scenarios: from anywhere in the repository, it
runs `go mod tidy` in every committed Go module under `scenarios/` and `tools/`.
The modules under `tools/` go first, because a domain's module pulls them in
through `replace` and tidies against their requirements. Bumping a `tools/`
module is what leaves a domain's `go.mod` and `go.sum` stale. CI runs `relock`
on Renovate PRs and commits the result. Run it by hand when a build complains
about a missing `go.sum` entry:

```sh
otel-conformance-go relock
```
