# PHP HTTP conformance scenarios

PHP measures these HTTP libraries and frameworks through their published
auto-instrumentation packages.

| Scenario | Side | Instrumentation |
| --- | --- | --- |
| CakePHP | server | `open-telemetry/opentelemetry-auto-cakephp` |
| CodeIgniter | server | `open-telemetry/opentelemetry-auto-codeigniter` |
| curl | client | `open-telemetry/opentelemetry-auto-curl` |
| Guzzle | client | `open-telemetry/opentelemetry-auto-guzzle` |
| Laravel | server | `open-telemetry/opentelemetry-auto-laravel` |
| PSR-15 | server | `open-telemetry/opentelemetry-auto-psr15` |
| PSR-18 | client | `open-telemetry/opentelemetry-auto-psr18` |
| ReactPHP | client | `open-telemetry/opentelemetry-auto-reactphp` |
| Slim | server | `open-telemetry/opentelemetry-auto-slim` |
| Symfony | server | `open-telemetry/opentelemetry-auto-symfony` |
| Symfony HTTP Client | client | `open-telemetry/opentelemetry-auto-symfony` |
| WordPress | server | `open-telemetry/opentelemetry-auto-wordpress` |
| Yii | server | `open-telemetry/opentelemetry-auto-yii` |

Each instrumentation side is its own Composer package with a committed
`composer.lock`. `otel-conformance-php install` installs the dependencies
from that lockfile without requiring a PHP-wide build root. All packages use
the path dependency from [`tools/http/test-client/php`](../../../tools/http/test-client/php).
Client packages also use [`tools/php/scenario`](../../../tools/php/scenario)
to read the mock server's URL.

The measured releases emit stable HTTP attributes by default. Runs therefore
need no `OTEL_SEMCONV_STABILITY_OPT_IN`.

## Request-scoped server lifecycle

Server scenarios run under PHP's built-in server rather than a long-lived event
loop. Like PHP-FPM, `php -S` loads Composer and the OpenTelemetry SDK in each
request and runs shutdown handlers when that request finishes. Each request
therefore flushes its telemetry through the SDK lifecycle PHP users run.

`otel-conformance-php serve` is the parent process. It starts the built-in
server on the port chosen by `otel-http-drive`, lets `php -S` inherit the
launcher's standard output and standard error, and stops it when the driver
closes standard input. The workload itself stays ordinary
framework or PSR code.

## Running

Install PHP 8.4.1 or later and Composer, and enable the `opentelemetry` and
`grpc` extensions. Each scenario's `conformance.yaml` sets
`OTEL_PHP_AUTOLOAD_ENABLED=true` and selects OTLP over gRPC for Weaver
live-check. CI also enables `protobuf`, which the locked packages suggest
for performance.

Some scenarios need additional extensions:

- CakePHP and CodeIgniter: `intl` and `mbstring`.
- curl, PSR-18, and Symfony HTTP Client: `curl`.
- WordPress: `pdo_sqlite` for its local SQLite database; no external service.

Then install the Python runner commands and run the package from the
repository root:

```sh
pip install -e tools/runner -e tools/http/runner -e tools/http/mock-server \
  -e tools/http/test-client/python -e tools/php
otel-conformance scenarios/http/php/slim/opentelemetry-slim/server
otel-conformance scenarios/http/php/guzzle/opentelemetry-guzzle/client
otel-conformance scenarios/http/php/cakephp/opentelemetry-cakephp/server
otel-conformance scenarios/http/php/symfony-http-client/opentelemetry-symfony/client
```
