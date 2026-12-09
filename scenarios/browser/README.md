# Browser conformance scenarios

What a browser instrumentation emits from a real page, checked against the
semantic conventions and recorded as committed coverage.

```text
js/<browser>/<instrumentation>/
    conformance.yaml    how to run it
    data.json           the coverage it produced, committed
```

These scenarios use [`browser-conformance`](../../tools/browser/runner), which
pins the upstream registry independently of the HTTP domain. It checks
`exception` and `browser.web_vital` events without classifying spans.

[`tools/js/browser-runner`](../../tools/js/browser-runner), which the HTTP
Fetch scenario also uses, serves each page and relays its OTLP exports to the
runner. See [`js/`](js/README.md) for the build root and how to run the workloads.

## Workloads

Each scenario opens one page in headless Chrome, and each page registers one
module of `@opentelemetry/browser-instrumentation`, so a scenario's report holds
one instrumentation scope:

| Scenario     | Module                    | Event               |
| ------------ | ------------------------- | ------------------- |
| `errors`     | `experimental/errors`     | `exception`         |
| `console`    | `experimental/console`    | `browser.console`   |
| `web_vitals` | `experimental/web-vitals` | `browser.web_vital` |

The errors page throws an asynchronous `TypeError` and rejects an unhandled
promise with an `Error`, then waits for one exception event of each type.
The console page calls `console.log`, `console.warn` and `console.error`, then
waits for three `browser.console` events without checking which console methods
emitted them. The web-vitals page appends a heading to trigger paint and waits for
one `browser.web_vital` event, so it does not establish coverage of every
web vital, including interaction and page-lifecycle measurements.

`browser.console` is not in the registry at the pinned version, so its findings
are recorded rather than its attributes.

## Not covered yet

Only three of the twelve modules in `@opentelemetry/browser-instrumentation`
0.13.0 are measured: `errors`, `console` and `web-vitals`. `document-load`,
`element-timing`, `long-animation-frame`, `navigation`, `navigation-timing`,
`resource-timing`, `user-action`, `fetch` and `xhr` are not. The current
scenarios emit events only. To measure spans from `fetch` or `xhr`, use an
HTTP-domain scenario such as
[HTTP Fetch](../http/js/fetch/opentelemetry-fetch/client/conformance.yaml).
