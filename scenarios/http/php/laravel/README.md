# Laravel HTTP conformance scenarios

This server workload is measured with Laravel auto-instrumentation. See the
[PHP prerequisites and run instructions](../README.md).

Laravel's SPI-based hooks require the optional `tbachert/spi` Composer plugin.
Its package enables the plugin in `config.allow-plugins` so Composer builds
the SDK's provider registry.
