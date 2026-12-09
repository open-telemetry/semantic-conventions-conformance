---
applyTo: "tools/go/scenariosdk/**"
---

# Go scenario SDK

- Cover the missing-endpoint case by calling `Initialize` with
  `OTEL_EXPORTER_OTLP_ENDPOINT` genuinely unset, not set to an empty string.
  Verify that initialization fails early with an error naming the variable.

- Test that SDK shutdown delivers pending spans and metrics to their exporters
  before returning. Keep the test telemetry pending until shutdown so batch or
  periodic exports cannot satisfy the assertion.
