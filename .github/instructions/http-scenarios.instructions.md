---
applyTo: "scenarios/http/**"
---

# HTTP scenarios

- HTTP server workloads declare matching routes in their framework's native routing model, using native parameterized mappings where supported. The shared contract specifies concrete exchanges, not a route-template syntax to implement across frameworks.

- Instrumentation launchers may load the server workload's routing definitions but must not define measured routes themselves.

- HTTP client and server scenarios use separate conformance directories, even when they share a library and instrumentation. Coverage aggregates all telemetry in a directory, so combining the two sides can hide signals emitted on the wrong side.
