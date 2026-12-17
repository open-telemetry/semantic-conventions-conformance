# HTTP conformance test client

The traffic and client telemetry expectations for HTTP conformance scenarios.
Every language reads [`contract.yaml`](contract.yaml), so clients send the same
requests and the runner checks each request independently.

## The contract

The document has a contract-level `description`, a `readiness` exchange, and a
`scenarios` list. Each scenario has a human-readable `description`, an
HTTP-specific `action`, and generic telemetry under `expect`. `readiness` has
the same `description` and `action`, and no `expect`, because nothing measures
it. Every language helper needs it, so a contract without it fails to load:

```yaml
description: Shared HTTP client requests and expected telemetry.
readiness:
  description: Checks whether the server is ready.
  action:
    request:
      method: GET
      path: /health
    response:
      status: 200
      body: '{"ok": true}'
scenarios:
  - description: Sends a request with a query string.
    action:
      request:
        method: GET
        path: /users/456?fields=name&verbose=true
      response:
        status: 200
        body: '{"id": 456, "name": "Alice"}'
    expect:
      spans:
        - match:
            kind: CLIENT
            attributes:
              http.request.method: GET
          expect:
            count: 1
            attributes:
              url.full:
                present: true
            semantic_conventions:
              http.response.status_code: 200
      events: []
```

The runner expands each entry into a separate scenario and passes its ordinal
through `OTEL_CONFORMANCE_SCENARIO_INDEX`. The language helper selects that
entry and sends only its request. A fresh weaver report checks one request, so
the two successful GETs cannot satisfy one aggregate count even though they
share the same method and status.

The runner requires one client span with the request method and `url.full`.
It checks `http.response.status_code` separately so a missing, mistyped or
incorrect status appears in the conformance report as a finding.
For 404 and 500 responses, it checks that `error.type` is present even if
the span status is unset. The [HTTP conventions](https://opentelemetry.io/docs/specs/semconv/http/http-spans/#http-client-span)
allow the status code, a thrown exception type or a component-specific error identifier.

The query request uses `/users/456`, distinct from the query-free `/users/123`
request. Server validation can therefore require `url.query` for that request
even when the instrumentation omits it.

A server declares matching routes in its framework's native form. This is
intentionally not contract data: route builders, annotations, compile-time
routing, and Servlet mappings have different construction models and may
report different native templates. What they share is the concrete traffic
their routes must answer.

The requests are fixed, so their statuses and response bodies are constants.
`${requestBody}` in a response inserts the body that arrived. The `readiness`
exchange is declared beside the measured `scenarios` rather than in them, so
`GET /health` is never measured.

### Server responses are checked centrally

A server scenario declares routes in the framework under test — that
declaration is what an instrumentation reads a route from, so there is no
avoiding one implementation per framework. Everything downstream is shared:
an exact lookup by concrete method and path can supply the status and body. The
external driver checks every answer and fails the run if it disagrees.
Statuses are compared exactly; bodies are compared as parsed JSON, since
whitespace and key order are each language's JSON writer's business.

## The two scenario shapes

A **server** scenario is a plain server process, in any language:

1. listen on the port in `OTEL_HTTP_SCENARIO_PORT`,
2. answer the exchanges through framework-native routes,
3. shut down when standard input closes — which is when its SDK flushes.

It never sends the requests itself. `otel-http-drive` does, from its own
process:

```yaml
scenarios:
  requests:
    run: otel-http-drive --serve <the server scenario command>
```

The driver picks a free port, starts the command, waits on the fixed readiness
request, sends the measured requests with the Python
standard library, then closes the command's standard input and exits with its
exit code. Driving from outside is what keeps a server run honest: no
instrumentation the scenario loads can reach the sender, so client spans it
never meant to produce cannot land in the report.

A **client** scenario is the sender, so it reads the runner-selected contract
entry and sends that request with the library under test. The runner starts
[`http-mock-server`](../mock-server) for it, because the directory declares it
under `server:`, and publishes the base URL as `${MOCK_SERVER_URL}`. That mock
server answers the same concrete exchanges from the same file, so a client is
measured against what a server scenario would have answered. Each client
package points `scenario_contract` at `contract.yaml` and declares one
`scenario_run` command.

## Per language

Each language gets a small helper here to read the contract, look up server
answers, and select one client request. None needs an HTTP client beyond the one
under test.

- [`python/`](python) — `otel_http_test_client`: the `otel-http-drive` command
  every language's server scenarios are driven by, `respond()` for answering
  concrete requests, and `serve()` for a Python server scenario. Client senders
  use `mock_server_url()` and `client_headers(body)`.
- [`java/`](java/README.md) — `HttpContract` reads the file, `HttpServerWorkload.respond`
  looks up answers for any JVM framework, and `HttpClientWorkload.drive` sends
  the one selected request. See its README for classpath setup and callback
  timing.
- [`js/`](js) — three Node modules: `contract` reads the file, `respond` looks
  up answers for any Node framework, and `drive` sends one runner-selected
  request through a caller-supplied sender. Its unit tests drive both halves
  against each other.
- [`dotnet/`](dotnet/README.md) — `HttpContract` reads the file,
  `HttpServerWorkload.Respond` looks up answers for any .NET framework, and
  `HttpClientWorkload.DriveAsync` sends one runner-selected request through a
  caller-supplied sender.
- [`ruby/`](ruby/README.md) — `OpenTelemetry::Conformance::HTTP` reads the file,
  `respond` looks up answers for any Ruby framework, and `drive` sends the
  measured requests together in one run through a caller-supplied sender.
- [`php/`](php) — `Contract` reads the file, `ServerWorkload::respond` looks up
  answers, and `ClientWorkload::drive` sends one runner-selected request
  through a caller-supplied function. Its unit tests drive both halves against
  each other.
- [`go/`](go/README.md) — `httpcontract`: `Respond` looks up answers for any Go
  framework and `Drive` sends one runner-selected request, with unit tests over
  both halves.
- [`rust/`](rust/README.md) — answers server requests and drives one
  runner-selected request through a caller-supplied async sender.
