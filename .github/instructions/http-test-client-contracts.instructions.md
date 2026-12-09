---
applyTo: "tools/http/test-client/**"
---

# HTTP test client contracts

- In `contract.yaml`, keep each measured HTTP client exchange's concrete `request` and expected
  `response` under `action` and its generic telemetry checks under `expect` in the same
  `scenarios` entry, rather than maintaining a separate telemetry fixture.
