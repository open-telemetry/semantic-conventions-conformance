---
applyTo: "scenarios/http/**"
---

# HTTP scenarios

- Where a framework provides native routing, HTTP server workloads declare routes for the shared exchanges in that model and dispatch only when the framework matches one of those routes, not as a fallback. Use native parameterized mappings where supported. The shared contract specifies concrete exchanges, not a route-template syntax to implement across frameworks.

- HTTP client and server scenarios use separate conformance directories, even when they share a library and instrumentation. Coverage aggregates all telemetry in a directory, so combining the two sides can hide signals emitted on the wrong side.
