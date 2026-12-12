---
applyTo: "tools/database/runner/src/database_conformance/**"
---

# Database runner

- A readiness probe or fail-fast initialization checks the backend state the fixture depends on before workloads start, not merely that it accepts a connection or login. Test writes use fresh scratch objects and clean up only what they create.

- A not-ready reply fails the startup gate. If the gate checks only an exit code, the readiness command must exit nonzero on a not-ready reply; verify this with the real client, not a mocked exit code.
