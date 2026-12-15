# Rust HTTP conformance scenarios

`scenarios/http/rust` is one Cargo workspace for the HTTP domain. Its committed
`Cargo.lock` pins the framework, instrumentation, OpenTelemetry SDK, and shared
Rust crates that every package in this domain builds against.

```text
actix-web/scenarios/                           plain Actix Web server workload
actix-web/opentelemetry-actix-web/server/      traced and measured server binary
awc/scenarios/                                 plain awc client workload
awc/opentelemetry-actix-web/client/            traced client binary
tower/scenarios/                               plain Tower HTTP server workload
tower/opentelemetry-instrumentation-tower/server/ traced and measured server binary
axum/scenarios/                                 plain Axum HTTP server workload
axum/opentelemetry-instrumentation-tower/server/ traced and measured server binary
../../../tools/http/test-client/rust/          shared HTTP contract
../../../tools/rust/scenario/                  environment and shutdown protocol
../../../tools/rust/scenario-sdk/              OTLP gRPC SDK bootstrap
```

The workload crates import no OpenTelemetry code. The Actix Web binary crates
add `opentelemetry-instrumentation-actix-web`: `RequestTracing` and
`RequestMetrics` wrap the server, while the crate's `awc` feature traces each
client request. The Tower binary wraps a plain Tower service with
`opentelemetry-instrumentation-tower` and uses Hyper only for HTTP transport.
It has no router-provided route metadata, so server spans have method-only
names and no `http.route`. Both server instrumentations emit the standard
HTTP server metrics.

The Tower instrumentation emits an empty `url.scheme` for the origin-form
request targets received by Hyper.

The Axum scenario uses the same Tower instrumentation at the Axum router layer.
Axum's native router supplies matched route templates to the instrumentation,
so its server telemetry is separate from the route-free Tower service above.

Client and server remain separate conformance packages and coverage files.
Combining them would let one side's telemetry hide a missing signal from the
other, even though one instrumentation crate covers both.

## Running one

Install the [pinned Rust toolchain](rust-toolchain.toml) and the
[pinned Weaver release](../../../tools/runner/README.md). From the repository
root, install the runner and Rust support, then run a package:

```sh
pip install -e tools/runner -e tools/http/runner -e tools/http/mock-server \
  -e tools/http/test-client/python -e tools/rust
otel-conformance scenarios/http/rust/actix-web/opentelemetry-actix-web/server
otel-conformance scenarios/http/rust/awc/opentelemetry-actix-web/client
otel-conformance scenarios/http/rust/tower/opentelemetry-instrumentation-tower/server
otel-conformance scenarios/http/rust/axum/opentelemetry-instrumentation-tower/server
```

`otel-conformance-rust build` compiles the package containing the current
scenario directory in release mode and records the executable's path.
`otel-conformance-rust run` executes that binary without invoking Cargo. On
Windows, the recorded path includes `.exe`.

Run all Rust checks from this directory:

```sh
cargo fmt --check
cargo clippy --workspace --all-targets -- -D warnings
cargo test --workspace
```
