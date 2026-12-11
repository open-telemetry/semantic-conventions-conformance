# JavaScript conformance scenarios

Everything a Node scenario shares: the support every scenario needs whatever
domain it measures, the SDK a library-instrumentation scenario configures for
itself, and the command that installs a Node build.

```text
scenarios/<domain>/js/      a domain's npm build root — workspaces and the lockfile
tools/js/scenario-support/  what a scenario needs before any telemetry
tools/js/scenario-sdk/      the SDK a library-instrumentation scenario owns
tools/js/browser-runner/    runs a browser scenario's page in headless Chrome
tools/js/src/               `otel-conformance-js`, the launcher
tools/js/tests/             the launcher's tests
```

## Testing the shared helpers

Run the commands below from the repository root. If Google Chrome is not
installed, install the Chromium fallback with the browser runner's locked
Playwright version:

```sh
npm ci --ignore-scripts --prefix tools/js/browser-runner
npm --prefix tools/js/browser-runner exec playwright-core install chromium
```

Run the HTTP test client, scenario SDK, and browser runner suites:

```sh
npm --prefix tools/js test
```

The command installs the locked dependencies and tests the source packages.

## A build root per domain

A domain's Node scenarios are one npm workspace, rooted at its own
`scenarios/<domain>/js` —
[`scenarios/http/js`](../../scenarios/http/js),
[`scenarios/gen-ai/js`](../../scenarios/gen-ai/js) and
[`scenarios/browser/js`](../../scenarios/browser/js). `otel-conformance-js` finds it
by searching upwards from the scenario directory for `package-lock.json`, so a
scenario file says nothing about how deep it is nested. Within a build,
packages are grouped by the library they instrument, so
`express/opentelemetry-express` sits beside the Express workload it launches.

The packages here are shared by depending on them by path, which npm installs
as copies rather than as links. That is what the build root's `.npmrc` asks
for, and it is not a detail: npm links a local package by symlinking it, and
Node then resolves that package's own imports from where it really lives —
outside the build, where nothing is installed. Copies put a shared package and
its dependencies in one tree. The cost is that editing a file here has no
effect on a scenario until the build root is installed again — which a run
always does, since every package's `setup:` installs before it runs, so a
scenario cannot measure a stale copy of what is here.

## What a scenario shares

Use [`scenario-support/`](scenario-support) for the runner's environment and
the driver's shutdown protocol without adding OpenTelemetry dependencies.

[`scenario-sdk/`](scenario-sdk) is the other half: the SDK, the OTLP exporter
and the flush on shutdown, for scenarios measuring explicit library
instrumentation. It takes the instrumentations to register and the workload to
run, and reads everything else — the endpoint, its protocol, the export
interval — from the environment the runner injected.

After the workload returns, it starts trace and log flushes and awaits both,
then flushes metrics, then performs normal SDK shutdown. The flush phases
share a 15-second budget, and a timeout or failed flush fails the scenario.

The workload arrives as a function rather than as a promise, because a Node
instrumentation patches a module as it is required and one required earlier is
never patched at all. Passing a function is what keeps the library under test
from being loaded before the instrumentation measuring it is registered:

```js
runScenario({ instrumentations: [new ExpressInstrumentation()] }, () =>
  require("@otel-conformance/express-scenarios").serve(),
);
```

## Browser scenarios

[`browser-runner/`](browser-runner) runs a scenario whose code has to execute
in a page. `index.js` is the Node half: it bundles the page with esbuild,
serves it, and opens it in the Chrome the machine already has through
`playwright-core`, falling back to Playwright's own Chromium. `page.js` is the
page half, which hands the workload to `index.js` and says where to export:

```js
exposeScenario(async ({ exchanges }) => {
  // register instrumentations exporting to exportUrl("traces"), then
  return drive(location.origin, exchanges);
});
```

Everything is one origin, so the page never needs a CORS preflight. Exports
under `/_otel-conformance/v1/` are relayed to the endpoint the runner
injected, and an export it does not accept fails the run. Any other path is proxied to `MOCK_SERVER_URL` when there is one, so a request
keeps the contract's path and query. A scenario declares
`otlp_protocol: http/protobuf`, as a browser cannot export gRPC.

A run is bounded: an error thrown while the page loads fails it at once with
that error, the workload gets 30 seconds, and the page's console and errors go
to stderr.

`browser-runner/tracing` exports `runWithTracing`, which registers the supplied
instrumentations and runs a workload with a provider and OTLP exporter. It
waits up to 20 seconds for the expected span count and flushes the provider.
Browser instrumentations can end spans after the workload returns, once
resource timing arrives. If the wait times out, the run fails with the expected
and exported span counts.
Fetch and XMLHttpRequest use this setup. Their decoded-span integration tests
share `assertSelectedHttpClientSpan` from `browser-runner/testing`, including
the mock server, export receiver, and protobuf decoder.

## CommonJS, not ESM

Scenarios are CommonJS because that is what Node's instrumentations can
actually see. `@opentelemetry/instrumentation-express` patches Express through
`require`, and an ESM `import` of the same package bypasses that entirely: a
measured run under ESM produced a bare `GET` server span with no `http.route`
and no Express spans at all, and recovering them needed the deprecated
`--experimental-loader` hook on every command line. Under CommonJS, "register
before the library is loaded" is a plain ordering of `require` calls.

## `otel-conformance-js`

Installs a Node conformance build, so no `conformance.yaml` restates how npm is
invoked:

```yaml
setup: otel-conformance-js install
```

That is the only Node step a scenario file cannot name portably. Running one is
`node`, an executable everywhere; `npm` is a shell script with a `.cmd` shim on
Windows, and the runner starts a declared command directly rather than through
a shell, so a bare `npm ci` in `setup:` fails there.

`install` runs `npm ci` at the build root, so a scenario gets the versions the
committed lockfile pins rather than whatever resolves today, and every package
in the build is installed once however deep its own directory sits.

Run `relock` after changing dependencies in a shared `file:` package or when
`npm ci` reports that the lockfile is out of sync:

```sh
otel-conformance-js relock
```

From anywhere in the repository, `relock` regenerates every tracked
`package-lock.json` under `scenarios/` and `tools/` using
`npm install --package-lock-only --ignore-scripts`. It installs nothing and runs
no scripts. It refreshes copied `file:` packages and their dependencies from the
current manifests while preserving unrelated registry pins.

If regeneration fails, `relock` stops and restores that project's lockfile
byte for byte. Earlier successful updates remain; fix the reported error and
rerun. CI runs `relock` on Renovate PRs and commits the result.
