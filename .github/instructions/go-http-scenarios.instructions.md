---
applyTo: "scenarios/http/go/**"
---

# Go HTTP scenarios

- If a workload has no primary virtual server name, leave that middleware setting
  unset; pass `""` where the API uses it to mean unknown. `httpserver.Host` is the
  bind address, and passing it as the name overrides the middleware's derivation
  of `server.address` from `req.Host`.

- Go HTTP server launchers that own an SDK pass the instrumented server callback
  to `scenariomain.RunServer`, which handles stdin EOF, SDK initialization and
  shutdown, and fatal errors. SDK-free OBI launchers use `scenario.RunServer`.
