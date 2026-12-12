---
applyTo: "tools/database/runner/src/database_conformance/**"
---

# Database runner

- If a backend accepts connections before it finishes starting, the readiness probe waits for
  the remaining startup step. For example, SQL Server can accept logins while its databases
  are still recovering, so its probe waits for them to report `ONLINE`.

- A not-ready reply fails the startup gate. If the gate checks only an exit code, the readiness command must exit nonzero on a not-ready reply; verify this with the real client, not a mocked exit code.
