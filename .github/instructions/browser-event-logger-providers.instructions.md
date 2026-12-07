---
applyTo: "scenarios/browser/js/chrome/opentelemetry-browser-instrumentation/**"
---

# Browser event logger providers

- Browser event modules that accept an explicit logger provider receive the scenario's provider through `enable({ loggerProvider: provider })` rather than through global registration. This keeps unrelated page code from exporting through that provider by default.
