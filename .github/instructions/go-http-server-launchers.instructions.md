---
applyTo: "scenarios/http/go/**"
---

# Go HTTP server launchers

- Leave the primary virtual server name unset when the workload does not configure one. Pass
  `""` to middleware APIs that require a name argument. `httpserver.Host` is the listener's
  bind address, not a virtual server name; passing it overrides request-based derivation of
  `server.address`.

- Server launchers that own an OpenTelemetry SDK delegate stdin EOF handling, SDK startup and
  shutdown, and fatal error reporting to `scenariomain.RunServer`. OBI launchers use the
  SDK-free `scenario.RunServer` path.
