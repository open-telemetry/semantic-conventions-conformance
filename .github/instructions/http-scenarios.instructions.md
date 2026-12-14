---
applyTo: "scenarios/http/**"
---

# HTTP scenarios

- Shared HTTP server workloads declare matching routes in their framework's native routing model, using native parameterized mappings where supported. The shared contract specifies concrete exchanges, not a route-template syntax to implement across frameworks.

- If an HTTP server scenario runs its server in a task or thread that can stop on its own, wait for the server and stdin EOF together, so a server that stops first fails the run without waiting for EOF.

- If Go HTTP server middleware takes a primary server name, leave it unset unless the workload configures one. Let the instrumentation derive `server.address` from the request rather than passing the listener's bind address as the server name.

- HTTP client and server scenarios use separate conformance directories, even when they share a library and instrumentation. Coverage aggregates all telemetry in a directory, so combining the two sides can hide signals emitted on the wrong side.
