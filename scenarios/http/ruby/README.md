# Ruby HTTP conformance scenarios

The scenario Gemfiles require Ruby 4.0 (`>= 4.0`, `< 4.1`). Each side is a
separate locked Bundler package:

```text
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
through path dependencies, and neither package writes to the user-wide gem
installation. See the [HTTP run instructions](../README.md#running-one).

## Exporter configuration

Ruby exporters use OTLP/HTTP protobuf, so each Ruby package selects it at the
package level:

```yaml
otlp_protocol: http/protobuf
```

The runner gives the package a generic HTTP endpoint. The Ruby exporters append
the signal-specific `/v1/traces`, `/v1/metrics`, and `/v1/logs` paths and
export to Weaver's OTLP/HTTP endpoint.
