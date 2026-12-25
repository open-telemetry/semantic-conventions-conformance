# Browser conformance scenarios

What a browser instrumentation emits from a real page, checked against the
semantic conventions and recorded as committed coverage.

```text
js/<browser>/<instrumentation>/
    conformance.yaml    how to run it
    data.json           the coverage it produced, committed
```

These scenarios use [`browser-conformance`](../../tools/browser/runner) to
check emitted events against the
[client-side registry](https://github.com/open-telemetry/semantic-conventions-client-side),
pinned independently of the HTTP domain. The runner does not classify spans.

[`tools/js/browser-runner`](../../tools/js/browser-runner), which the HTTP
Fetch scenario also uses, serves each page and relays its OTLP exports to the
runner. See the [JavaScript run instructions](js/README.md#running) for setup
and commands.

## Workloads

Each scenario opens one page in a headless browser and enables one module of
`@opentelemetry/browser-instrumentation`.

| Scenario     | Module                    | Expected event      |
| ------------ | ------------------------- | ------------------- |
| `errors`     | `experimental/errors`     | `exception`         |
| `console`    | `experimental/console`    | `browser.console`   |
| `web_vitals` | `experimental/web-vitals` | `browser.web_vital` |

The errors page throws a `TypeError` from a timer and triggers an unhandled
promise rejection with an `Error`. It waits for at least one `exception`
event of each type.

The console page calls `console.log`, `console.warn` and `console.error`.
It waits for at least three `browser.console` events without checking which
console methods emitted them.

The web-vitals page appends a heading to trigger paint. It waits for at least
one `browser.web_vital` event without requiring a particular metric. The
workload does not simulate user interactions or changes in page visibility.

See [`data.json`](js/chrome/opentelemetry-browser-instrumentation/data.json)
for recorded coverage and findings.

## Not covered yet

Only three of the twelve modules in `@opentelemetry/browser-instrumentation`
0.13.0 are measured: `errors`, `console` and `web-vitals`. `document-load`,
`element-timing`, `long-animation-frame`, `navigation`, `navigation-timing`,
`resource-timing`, `user-action`, `fetch` and `xhr` are not. The current
scenarios emit events only. To measure spans from `fetch` or `xhr`, use an
HTTP-domain scenario such as
[HTTP Fetch](../http/js/fetch/opentelemetry-fetch/client/conformance.yaml).
