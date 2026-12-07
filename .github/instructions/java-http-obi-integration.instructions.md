---
applyTo: "scenarios/http/java/**"
---

# Java HTTP OBI integration

- Java HTTP OBI runs target the shared uninstrumented workload through the common `ScenarioLauncher` path, which waits once at the gate before dispatch. Do not interpose a framework-specific `main` just to wait at the gate or supply a pass-through callback.

- The Java HTTP README names the compatibility blocker when a framework has measured instrumentation variants but deliberately has no OBI package because OBI cannot run. The comparison distinguishes an unsupported combination from unfinished coverage.
