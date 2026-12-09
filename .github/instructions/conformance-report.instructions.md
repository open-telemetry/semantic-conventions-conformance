---
applyTo: "tools/report/**"
---

# Conformance report

- Report explanations distinguish Weaver severities from the runner's current retention
  policy: `data.json` records only `violation` findings, not `improvement` or `information`.
  An empty stored list means no recorded violations, not necessarily no advice.

- Coverage explanations distinguish emissions in the last committed scenario `data.json`
  from the pinned semantic-conventions registry used to score them. A registry-only change
  can alter coverage without an instrumentation upgrade or a fresh scenario run.
