# Python HTTP conformance scenarios

These workloads exercise Python HTTP clients and servers against the
[shared HTTP contract](../../../tools/http/test-client/contract.yaml).
Workloads live in `<library>/scenarios/`; each instrumentation side has its own
`pyproject.toml`, `uv.lock`, and entry program.

## Running

Install uv and the [pinned Weaver release](../../../tools/runner/README.md)
and make sure both are on `PATH`. From the repository root, install the runner
and run one of the packages below. uv installs the workload's launcher and
dependencies from that package's lockfile.

```sh
pip install -e tools/runner -e tools/http/runner -e tools/http/mock-server \
  -e tools/http/test-client/python
otel-conformance scenarios/http/python/aiohttp/opentelemetry-aiohttp-client/client
otel-conformance scenarios/http/python/aiohttp/opentelemetry-aiohttp-server/server
otel-conformance scenarios/http/python/asgi/opentelemetry-asgi/server
otel-conformance scenarios/http/python/django/opentelemetry-django/server
otel-conformance scenarios/http/python/falcon/opentelemetry-falcon/server
otel-conformance scenarios/http/python/fastapi/opentelemetry-fastapi/server
otel-conformance scenarios/http/python/flask/opentelemetry-flask/server
otel-conformance scenarios/http/python/httpx/opentelemetry-httpx/client
otel-conformance scenarios/http/python/pyramid/opentelemetry-pyramid/server
otel-conformance scenarios/http/python/requests/opentelemetry-requests/client
otel-conformance scenarios/http/python/starlette/opentelemetry-starlette/server
otel-conformance scenarios/http/python/tornado/opentelemetry-tornado/server
otel-conformance scenarios/http/python/urllib/opentelemetry-urllib/client
otel-conformance scenarios/http/python/urllib3/opentelemetry-urllib3/client
otel-conformance scenarios/http/python/wsgi/opentelemetry-wsgi/server
```
