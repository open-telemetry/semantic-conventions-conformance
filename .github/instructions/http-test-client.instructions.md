---
applyTo: "tools/http/test-client/**"
---

# HTTP test client

- In each indexed exchange in the shared HTTP `contract.yaml`, keep the concrete
  request and response under `action` and the generic telemetry checks under
  `expect`. Do not keep request-derived checks or counts in separate fixtures.
