# Browser conformance scenarios in JavaScript

```text
chrome/scenarios/                               what each page does, no OTel
chrome/opentelemetry-browser-instrumentation/   run.js, pages/, conformance.yaml
```

This directory is the build root: one npm workspace with a committed lockfile.

See the [browser domain README](../README.md#workloads) for what the workloads
exercise.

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
