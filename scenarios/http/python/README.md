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
otel-conformance scenarios/http/python/aiohttp/obi/client
otel-conformance scenarios/http/python/aiohttp/obi/server
otel-conformance scenarios/http/python/aiohttp/opentelemetry-aiohttp-client/client
otel-conformance scenarios/http/python/aiohttp/opentelemetry-aiohttp-server/server
otel-conformance scenarios/http/python/asgi/obi/server
otel-conformance scenarios/http/python/asgi/opentelemetry-asgi/server
otel-conformance scenarios/http/python/django/obi/server
otel-conformance scenarios/http/python/django/opentelemetry-django/server
otel-conformance scenarios/http/python/falcon/obi/server
otel-conformance scenarios/http/python/falcon/opentelemetry-falcon/server
otel-conformance scenarios/http/python/fastapi/obi/server
otel-conformance scenarios/http/python/fastapi/opentelemetry-fastapi/server
otel-conformance scenarios/http/python/flask/obi/server
otel-conformance scenarios/http/python/flask/opentelemetry-flask/server
otel-conformance scenarios/http/python/httpx/obi/client
otel-conformance scenarios/http/python/httpx/opentelemetry-httpx/client
otel-conformance scenarios/http/python/pyramid/obi/server
otel-conformance scenarios/http/python/pyramid/opentelemetry-pyramid/server
otel-conformance scenarios/http/python/requests/obi/client
otel-conformance scenarios/http/python/requests/opentelemetry-requests/client
otel-conformance scenarios/http/python/starlette/obi/server
otel-conformance scenarios/http/python/starlette/opentelemetry-starlette/server
otel-conformance scenarios/http/python/tornado/obi/server
otel-conformance scenarios/http/python/tornado/opentelemetry-tornado/server
otel-conformance scenarios/http/python/urllib/obi/client
otel-conformance scenarios/http/python/urllib/opentelemetry-urllib/client
otel-conformance scenarios/http/python/urllib3/obi/client
otel-conformance scenarios/http/python/urllib3/opentelemetry-urllib3/client
otel-conformance scenarios/http/python/wsgi/obi/server
otel-conformance scenarios/http/python/wsgi/opentelemetry-wsgi/server
```

The `obi` packages need `pip install -e tools/obi` and a Linux host with BTF,
as root or with passwordless `sudo -n`. See
[its README](../../../tools/obi/README.md). OBI reads `service.version` from the
nearest `pyproject.toml`, so these packages report their own placeholder
version, `0.0.0`.

OBI doesn't know these servers' routes, so their server spans omit
`http.route`. See [OBI's route settings](../../../tools/obi/README.md#configuration).
