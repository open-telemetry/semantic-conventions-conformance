# HTTP conformance scenarios

What HTTP instrumentations emit, checked against the
[HTTP semantic conventions][http] and recorded as committed coverage.

```text
<language>/<library>/<instrumentation>/<side>/
    conformance.yaml    how to run it
    data.json           the coverage it produced, committed
rust/<library>/<instrumentation>/<side>/
    Cargo.toml          the measured binary package
    conformance.yaml    how to run it
    data.json           the coverage it produced, committed
```

A language that needs a build of its own has a build root directly under this
one: the version-pinned Gradle build under [`java/`](java/README.md) and the
solution under [`dotnet/`](dotnet/README.md), plus [`go/`](go/README.md) and
[`js/`](js/README.md), whose READMEs explain the Go module and the npm
workspace they root.

An instrumentation's directory holds everything about it, the way a gen-ai
one holds its `pyproject.toml` beside its `conformance.yaml`. Java uses a
Gradle project that builds its `main` classes, while PHP uses one locked
Composer package per side. `scenarios/` holds telemetry-free workload code:

```text
java/armeria/scenarios/                  what the client and server do, no OTel
java/armeria/opentelemetry-javaagent/    build.gradle.kts, src/, client/, server/
java/armeria/opentelemetry-library/      build.gradle.kts, src/, client/, server/
php/<library>/scenarios/                  PHP library workload, no OTel
php/<library>/<instrumentation>/          composer.json, lock, client/ or server/
```

The `main` classes are per instrumentation because attaching library
instrumentation is code rather than a command-line flag; everything they do
beyond that is in `scenarios/`.

A Python instrumentation has nothing to build. Its workload is a module in
`python/<library>/scenarios/`, and each `<side>/` directory holds the
`pyproject.toml` and `uv.lock` that pin one instrumentation, next to the
`scenario.py` that turns it on before handing the workload to the harness. The
`obi` directories turn nothing on: their `scenario.py` waits at
[`otel-conformance-obi`](../../tools/obi)'s gate and is instrumented from
outside.

See [`ruby/`](ruby/README.md) for its runtime, locked package setup, and
exporter configuration, and [`php/`](php/README.md) for Composer installation
and the request-scoped server lifecycle.

In Rust the split is between crates. Its plain workload crates hold native
Actix Web and Axum routes, a Tower HTTP service, and the awc request sequence
without importing OpenTelemetry. The instrumentation-specific binary crates
install their middleware around those workloads. One Cargo workspace at `rust/`
includes the shared crates under `tools/` and commits one lockfile for all of
them. The Tower service uses Hyper for HTTP transport without a router, so it
does not provide `http.route` or route-template span names.

## The scenario contract

[`contract.yaml`](../../tools/http/test-client/contract.yaml) combines each
client request and response with its telemetry expectations. The runner turns
every list entry into a separate scenario, while language helpers select the
same entry through `OTEL_CONFORMANCE_SCENARIO_INDEX`. This keeps the traffic
shared without aggregating independent requests into one report.

| Request | What it is there for |
| --- | --- |
| `GET /health` | Readiness only. It is not a contract-list scenario. |
| `GET /users/123` | A parameterized route, so `http.route` is the template rather than the concrete path. |
| `GET /users/456?fields=name&verbose=true` | A query string, which is `url.query` and must not leak into `http.route`, `url.path` or the span name. Its distinct path lets validation identify this request when `url.query` is missing. |
| `POST /items` | A non-GET carrying a body. The answer echoes it, so a scenario that never read the body fails. |
| `GET /status/404` | A 4xx: `error.type` and `http.response.status_code`, on the span and the duration metric. |
| `GET /status/500` | A 5xx, which some instrumentations treat differently from a 4xx. |

The requests are fixed, so their statuses and bodies are constants — each entry
carries its answer literally, and `${requestBody}` is the one substitution. A
server declares matching routes in its framework's native form, which is
deliberately not contract data: route builders, annotations, compile-time
routing and Servlet mappings have different construction models and may report
different native templates. What they share is the concrete traffic those
routes must answer.

Server responses are checked centrally by `otel-http-drive`: statuses exactly
and bodies as parsed JSON, since whitespace and key order are each language's
JSON writer's business. Client conformance is decided by the common telemetry
contract instead.

See [`tools/http/test-client`](../../tools/http/test-client) for the per-
language helpers that read it.

## Both sides of the domain

A **server** scenario is a plain server process: it binds the port
`otel-http-drive` chose, answers the routes, and shuts down when the driver
closes its standard input. The driver sends the requests from outside, so a
server run records server telemetry only — no instrumentation the scenario
loads can reach the sender. A **client** scenario is the sender: it reads the
same contract and sends it with the library under test, pointed at
[`http-mock-server`](../../tools/http/mock-server), which the runner starts
because the directory declares it under `server:`.

Client and server packages stay separate even when they use the same library
and instrumentation. Coverage reduces all telemetry in a package, so combining
both sides could hide an unexpected client span in a server run or the reverse.

## Running one

For workload setup and commands, see the language guides:
[Java](java/README.md#running-one), [Go](go/README.md#running-one),
[JavaScript](js/README.md#running-one), [.NET](dotnet/README.md#running-one),
[Python](python/README.md#running), [Ruby](ruby/README.md#running),
[PHP](php/README.md#running), and [Rust](rust/README.md#running-one).

A finding weaver or a policy raises is a result, not a build break: CI runs
with `--report-only`. What must not change silently is `data.json`, which every
complete run rewrites and CI diffs. A divergence someone has looked at goes in
`expected_violations` with a reason.
See the [runner guide](../../tools/runner/README.md) for Weaver setup and the
`conformance.yaml` format.

[http]: https://opentelemetry.io/docs/specs/semconv/http/
