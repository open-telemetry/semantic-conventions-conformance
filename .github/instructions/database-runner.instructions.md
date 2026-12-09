---
applyTo: "tools/database/runner/src/database_conformance/**"
---

# Database runner

- A database readiness probe checks the backend state its fixture depends on, not merely that it accepts a connection or login. The probe does not apply the fixture itself.

- A not-ready reply fails the startup gate. If the gate checks only an exit code, the readiness command must exit nonzero on a not-ready reply; verify this with the real client, not a mocked exit code.
