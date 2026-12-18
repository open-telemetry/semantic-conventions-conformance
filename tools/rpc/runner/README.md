# RPC conformance

Runs a conformance directory against the [RPC semantic conventions][rpc],
using the pinned upstream registry and RPC call coverage classification.

```sh
pip install -e tools/runner -e tools/rpc/runner
rpc-conformance path/to/directory
```

A directory declaring `runner: rpc-conformance` uses the same domain with
`otel-conformance` and `pytest`. See [`tools/runner/README.md`](../../runner/README.md)
for directory structure and requirements, including Weaver.

The classifier records client and server RPC call coverage for spans carrying
`rpc.system.name`. The registry version is pinned in
[`versions.env`](src/rpc_conformance/versions.env). This runner adds no
domain-specific advice policies or server.

[rpc]: https://opentelemetry.io/docs/specs/semconv/rpc/
