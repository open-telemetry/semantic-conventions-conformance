---
applyTo: "tools/report/**"
---

# Conformance report

- When explaining findings, distinguish Weaver's three severity levels
  (`violation`, `improvement`, and `information`) from the report's current
  retention of only `violation` findings. An empty retained list does not mean
  Weaver found nothing.

- Coverage explanations name both inputs: the telemetry in the target's
  committed `data.json` and the domain's pinned semantic-convention registry.
  A new required attribute in the registry can lower coverage even if the
  instrumentation and its recorded telemetry have not changed.
