# Database conformance scenarios in Python

Workloads live under `shared/<system>/<client>/`. Each instrumentation has its
own `conformance.yaml`, `pyproject.toml`, `uv.lock`, and entry program under
`<system>/<client>/`.

The psycopg workload runs the synchronous client against the shared
[PostgreSQL contract](../../../tools/database/sql-test-client/README.md). Its
batch uses psycopg's pipeline mode.

## Running a package

Install uv and the [pinned Weaver release](../../../tools/runner/README.md), put
both on `PATH`, and make sure Docker is running. The runner starts and removes
the backend container for you. uv installs the workload's dependencies from the
package's lockfile.

From the repository root:

```sh
pip install -e tools/runner -e tools/database/runner
otel-conformance scenarios/database/python/postgresql/psycopg/opentelemetry-psycopg
```
