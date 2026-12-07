---
applyTo: ".github/**"
---

# Renovate SDK compatibility holds

- A Renovate `enabled: false` rule used solely to hold SDK updates for instrumentation compatibility does not suppress otherwise eligible updates once the workspace's pinned instrumentation no longer requires the older SDK line.
