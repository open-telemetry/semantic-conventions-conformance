# Ruby HTTP conformance scenarios

Each side is a separate locked Bundler package:

```text
excon/scenarios/client.rb
excon/opentelemetry-instrumentation-excon/client/
    Gemfile
    Gemfile.lock
    client.rb
    conformance.yaml
net_http/scenarios/client.rb
net_http/opentelemetry-instrumentation-net_http/client/
    Gemfile
    Gemfile.lock
    client.rb
    conformance.yaml
rack/scenarios/server.rb
rack/opentelemetry-instrumentation-rack/server/
    Gemfile
    Gemfile.lock
    scenario.rb
    conformance.yaml
```

[`otel-conformance-ruby`](../../../tools/ruby) finds the nearest `Gemfile` and
`Gemfile.lock`, installs the frozen bundle under that package's `vendor/bundle`,
and starts its entry point with `bundle exec ruby`. Repository helpers resolve
through path dependencies, and no package writes to the user-wide gem
installation.

## Running

Use Ruby 4.0 (`>= 4.0`, `< 4.1`) and Bundler, and install the
[pinned Weaver release](../../../tools/runner/README.md). From the repository
root, install the runner and Ruby support, then run a package:

```sh
pip install -e tools/runner -e tools/http/runner -e tools/http/mock-server \
  -e tools/http/test-client/python -e tools/ruby
otel-conformance scenarios/http/ruby/excon/opentelemetry-instrumentation-excon/client --report-only
otel-conformance scenarios/http/ruby/net_http/opentelemetry-instrumentation-net_http/client
otel-conformance scenarios/http/ruby/rack/opentelemetry-instrumentation-rack/server
```

## Exporter configuration

Ruby exporters use OTLP/HTTP protobuf, so each Ruby package selects it at the
package level:

```yaml
otlp_protocol: http/protobuf
```

The runner gives the package a generic HTTP endpoint. The Ruby exporters append
the signal-specific `/v1/traces`, `/v1/metrics`, and `/v1/logs` paths and
export to Weaver's OTLP/HTTP endpoint.
