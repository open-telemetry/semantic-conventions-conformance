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

Install Python 3.10 or later, Node.js with npm, and Chrome. For the required
Weaver release, see the [shared runner README](../../../tools/runner/README.md).
From the repository root, install the runners and JavaScript launcher, then run
the conformance directory:

```sh
pip install -e tools/runner -e tools/browser/runner -e tools/js
otel-conformance scenarios/browser/js/chrome/opentelemetry-browser-instrumentation
```

The setup step runs `otel-conformance-js install` to install the workspace's
locked npm dependencies before running the scenarios.

The scenarios use the Chrome already installed on the machine, on CI the one in
the `ubuntu-latest` image, so the browser version is not pinned. Set
`OTEL_CONFORMANCE_BROWSER_CHANNEL=msedge` to use Edge instead.
