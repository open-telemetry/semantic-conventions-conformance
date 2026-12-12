---
applyTo: "tools/database/runner/src/database_conformance/**"
---

# Database runner

- A database readiness probe checks the backend state its fixture depends on, not merely that it accepts a connection or login. It need not repeat work the initialization command already fails on, such as schema writes.

- A not-ready reply fails the startup gate. If the gate checks only an exit code, the readiness command must exit nonzero on a not-ready reply; verify this with the real client, not a mocked exit code.
