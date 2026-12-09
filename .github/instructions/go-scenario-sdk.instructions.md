---
applyTo: "tools/go/scenariosdk/**"
---

# Go scenario SDK tests

- Go scenario SDK initialization tests cover a genuinely unset `OTEL_EXPORTER_OTLP_ENDPOINT`,
  not just an empty value, and assert that initialization fails with an error naming the
  variable rather than falling back to a default collector.

- Go scenario SDK shutdown tests verify that spans and metric measurements pending when
  `Shutdown` starts reach their exporters before it returns. A scheduled export must not
  satisfy the assertion independently of shutdown.
