# OBI conformance scenarios

[OpenTelemetry eBPF Instrumentation (OBI)](https://github.com/open-telemetry/opentelemetry-ebpf-instrumentation)
instruments a process from outside it, so an OBI directory runs the same
uninstrumented workload as every other implementation of its library, with
no SDK and no agent in the process, and wraps the run command instead.

Run OBI scenarios on Linux, either as root or with passwordless `sudo -n`
(available on GitHub-hosted Linux runners). `install` checks those
requirements at `setup:`. OBI also needs kernel BTF at runtime; `install`
does not check for it.

For example:

```yaml
instrumentation_library: go.opentelemetry.io/obi
setup: otel-conformance-obi install -- otel-conformance-go build
scenarios:
  server:
    run: otel-http-drive --serve otel-conformance-obi run build/scenario
```

A directory is `<library>/obi/<side>/`, beside the library's other
implementations, so the report compares OBI with them library by library.

## `otel-conformance-obi`

`install [-- COMMAND...]` downloads the release pinned in
[`versions.env`](src/otel_conformance_obi/versions.env), checks the archive
against the SHA-256 pinned there for the host's architecture, unpacks it into
`~/.cache/otel-conformance/obi/<version>/`, then runs `COMMAND`, which is the
directory's own build step: `setup:` is one command. Renovate bumps the version
and maps each digest to the new release's archive.

`run [--exe GLOB] [--args GLOB] COMMAND...` runs a scenario:

1. Starts `COMMAND` with `OTEL_CONFORMANCE_GATE` set to the path of a named
   pipe and waits for the scenario to open it. Use
   [`scenario.Run` or `scenario.RunServer`](../go/scenario) in Go, or
   [`ScenarioLauncher`](../java/scenario-support/src/main/java/io/opentelemetry/conformance/scenario/ScenarioLauncher.java)
   to launch the scenario's `main` in Java. In other languages, open the pipe
   for reading before the workload and read to EOF. Start the workload only
   if the entire payload is the single ASCII byte `1`; otherwise exit without
   running it.
2. Starts OBI with [`obi.yaml`](src/otel_conformance_obi/obi.yaml). `--exe`
   matches the resolved executable path; `--args` matches the command line
   without `argv[0]`. With neither option, OBI selects `COMMAND`'s resolved
   executable. If a wrapper starts the workload, match the process that
   reaches the gate, usually with `--args` to distinguish it from other
   processes using the same Python or Java executable. The default configuration
   excludes the launcher, its ancestors, and its cleanup helper from matching.
3. Releases the workload only when `obi_instrumented_processes` reports a
   positive count for the executable name at the gate, so even the first
   request of a short run waits for instrumentation. Reaching the gate and
   attaching share one deadline, shorter than `otel-http-drive`'s startup
   timeout by default. On a timeout, check that the scenario uses the gate
   helper and that the selector matches the process at the gate.
4. Keeps OBI running for the settle period after `COMMAND` exits so it can
   export buffered telemetry. Keep `OTEL_CONFORMANCE_OBI_SETTLE` longer than
   both the span batch delay and the metric export interval. OBI does not
   export telemetry still buffered when it stops.

If the launcher dies, OBI stops, and the scenario's process group is stopped
whether the scenario is starting, waiting at the gate, or running. A scenario
still waiting at the gate does not start its workload.

`run` exits with `COMMAND`'s status. It fails instead if startup times out,
the scenario exits before reaching the gate or before OBI attaches, or OBI
exits before the launcher stops it.

## Configuration

[`obi.yaml`](src/otel_conformance_obi/obi.yaml) is an OBI Config v2 document.
`run` substitutes `${OBI_PROCESS_MATCH}`, `${OBI_LAUNCHER_PIDS}`, `${OBI_INTERNAL_METRICS_PORT}` (a free
local port for the internal metrics endpoint readiness is read from),
`${OTEL_EXPORTER_OTLP_ENDPOINT}` and `${OBI_METRIC_EXPORT_INTERVAL}` and passes
the result to `obi -config`. It
selects every attribute OBI can emit (`attributes.select: {"*": {include:
["*"]}}`) and every HTTP payload extractor with 64 KiB capture buffers, so a
run measures the most OBI can say, not its default subset.

The shared OBI configuration sets `unmatched: unset` for incoming and outgoing
routes and keeps framework route discovery enabled. When OBI doesn't know the
route, server spans omit `http.route`, client spans omit `url.template`, and the
span name is just the HTTP method. The pinned OBI release still emits
`http.route` on server metrics even when it doesn't know the route.

Keep `wakeup_len: 0` for short HTTP workloads. A higher threshold can leave
request telemetry buffered until OBI stops.

A replacement template must expose `obi_instrumented_processes` at `/metrics`
on `${OBI_INTERNAL_METRICS_PORT}` for readiness. It must also keep the exclude
rule for `${OBI_LAUNCHER_PIDS}` ahead of the include rule for
`${OBI_PROCESS_MATCH}`. Otherwise OBI can instrument the launcher, which may
share the scenario's executable name and release the gate early.

| Variable | |
| --- | --- |
| `OTEL_CONFORMANCE_OBI_BINARY` | a local OBI executable to use instead of the pinned release; the installer does not verify it, so use only a binary you trust to run as root |
| `OTEL_CONFORMANCE_OBI_CONFIG` | another config template, for example one adding `daemon.logging.debug_trace_output: text` |
| `OTEL_CONFORMANCE_OBI_READY_TIMEOUT` | seconds for the scenario to reach the gate and OBI to attach to it, together (45); for HTTP server runs, leave enough of the driver's startup budget for the server to answer readiness after the gate opens |
| `OTEL_CONFORMANCE_OBI_SETTLE` | seconds OBI keeps running after `COMMAND` exits (3) |

OBI logs to the launcher's standard error, so the runner shows it next to the
scenario's own output when a scenario fails. Standard output stays the
scenario's.
