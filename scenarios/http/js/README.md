# HTTP conformance scenarios in JavaScript

Node's HTTP instrumentations, measured against
[the same contract](../../../tools/http/test-client/contract.yaml) as every
other language.

```text
express/scenarios/                    what the server does, no OTel
express/opentelemetry-express/        server.js, server/
fetch/scenarios/                      what the browser Fetch client does, no OTel
fetch/opentelemetry-fetch/            browser.js, client/
fetch/opentelemetry-browser-instrumentation/ browser.js, client/
http/scenarios/                       built-in client and server, no OTel
http/opentelemetry-http/              client.js, server.js, client/, server/
undici/scenarios/                     what the client does, no OTel
undici/opentelemetry-undici/          client.js, client/
xml-http-request/scenarios/           what the browser XMLHttpRequest client does, no OTel
xml-http-request/opentelemetry-xml-http-request/ browser.js, client/
xml-http-request/opentelemetry-browser-instrumentation/ browser.js, client/
```

This directory is the build root: one npm workspace, whose `package.json` and
`package-lock.json` are committed so a run measures pinned versions. It pulls
in the shared packages under [`tools/js`](../../../tools/js) and
[`tools/http/test-client/js`](../../../tools/http/test-client/js) by path rather
than restating them.

A `<library>/scenarios` package is the workload with no OpenTelemetry in it at
all, so a second instrumentation of the same library measures the same
behavior. Each `<instrumentation>` package is only the launch: it registers what
it is measuring and hands the workload over.

Client and server are separate packages even where one library has both, since
coverage reduces everything a package emits and combining them could hide a
client span in a server run.

## Browser setup

Fetch and XMLHttpRequest use the
[shared browser runner](../../../tools/js/README.md#browser-scenarios).

Use an installed Google Chrome, or run these commands in this directory
with Node 22.19.0 or newer to install the Chromium fallback from the locked
workspace:

```sh
npm ci
npm exec playwright-core install chromium
```

## Running one

Use Node 22.19.0 or newer for any of these runs: setup installs the whole
workspace, and the locked `undici` dependency requires it.

```sh
pip install -e tools/runner -e tools/http/runner -e tools/http/mock-server \
  -e tools/http/test-client/python -e tools/js
otel-conformance scenarios/http/js/express/opentelemetry-express/server
otel-conformance scenarios/http/js/fetch/opentelemetry-fetch/client
otel-conformance scenarios/http/js/fetch/opentelemetry-browser-instrumentation/client
otel-conformance scenarios/http/js/http/opentelemetry-http/client
otel-conformance scenarios/http/js/http/opentelemetry-http/server
otel-conformance scenarios/http/js/undici/opentelemetry-undici/client
otel-conformance scenarios/http/js/xml-http-request/opentelemetry-xml-http-request/client
otel-conformance scenarios/http/js/xml-http-request/opentelemetry-browser-instrumentation/client
```

The Express server run registers both `@opentelemetry/instrumentation-express`
and `@opentelemetry/instrumentation-http`. The HTTP instrumentation creates the
server span, which the report includes under Express.

Each package's `setup:` is `otel-conformance-js install`, which installs this
whole workspace from the lockfile. Because the shared packages are installed as
copies rather than links, editing one under `tools/` takes effect on the next
install — which every run performs, so no run measures a stale copy, but an
`npm ci` here is what makes an edit visible to anything else.

Run the HTTP scenario tests and the formatter from the repository root after
installing the workspace and setting up a browser as described above:

```sh
npm --prefix scenarios/http/js test
npm --prefix scenarios/http/js run format:check
```

Run the [shared helper suites](../../../tools/js/README.md#testing-the-shared-helpers)
separately.
