# Browser conformance scenarios in JavaScript

```text
chrome/scenarios/                               what each page does, no OTel
chrome/opentelemetry-browser-instrumentation/   run.js, pages/, conformance.yaml
```

This directory is the build root: one npm workspace with a committed lockfile.

Each scenario opens one page in headless Chrome, and each page registers one
module of `@opentelemetry/browser-instrumentation`, so a scenario's report holds
one instrumentation scope:

| Scenario     | Module                    | Event               |
| ------------ | ------------------------- | ------------------- |
| `errors`     | `experimental/errors`     | `exception`         |
| `console`    | `experimental/console`    | `browser.console`   |
| `web_vitals` | `experimental/web-vitals` | `browser.web_vital` |

The errors page waits for one `TypeError` and one `Error` exception event.
The console page waits for three `browser.console` events without checking
which console methods emitted them. The web-vitals page waits for
one `browser.web_vital` event, so it does not establish coverage of every
web vital, including interaction and page-lifecycle measurements.

`browser.console` is not in the registry at the pinned version, so its findings
are recorded rather than its attributes.

## Running

Use Python 3.10 or later and Node.js 22.15.0 or later with npm. The locked
workspace dependencies set the Node.js minimum. Install the
[pinned Weaver release](../../../tools/runner/README.md) and make sure
`weaver` is on `PATH`.

Use an installed Chrome, or set `OTEL_CONFORMANCE_BROWSER_CHANNEL=msedge` to
use an installed Edge. CI uses the Chrome provided by `ubuntu-latest`, so the
browser version is not pinned.

From the repository root, in an activated Python virtual environment, install
the runners and `otel-conformance-js`, then run the scenarios:

```sh
python -m pip install -e tools/runner -e tools/browser/runner -e tools/js
otel-conformance scenarios/browser/js/chrome/opentelemetry-browser-instrumentation --report-only
```

The runner calls `otel-conformance-js install` to install the workspace's
locked npm dependencies, so you do not need to run `npm ci` separately. As in
CI, `--report-only` treats semantic convention violations as warnings; scenario
crashes and missing expected telemetry still fail the run.
