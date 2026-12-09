---
applyTo: "tools/python/src/otel_conformance_python/**"
---

# Python launcher

- In the programmatic launcher, use the same helper at the start of each
  `force_flush` phase and retry to compute `timeout_millis`: whole milliseconds
  remaining until the original 15-second monotonic deadline, clamped at zero.
  Do not reuse an earlier allowance or start a new budget.
