---
applyTo: "tools/browser/runner/tests/**"
---

# Coverage model test skips

- Browser tests that need `DOMAIN.coverage_model` skip if Weaver is missing or the pinned registry cannot be fetched or resolved, including offline runs with Weaver installed. Handle `WeaverNotInstalledError` and registry `OSError` or `RuntimeError` during setup only; assertions on a loaded model still fail normally.
