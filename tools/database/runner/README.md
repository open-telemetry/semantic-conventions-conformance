# Database conformance

Runs a conformance directory against the
[database semantic conventions][database], with the upstream registry and
coverage reduction already wired in.

```sh
pip install -e tools/runner -e tools/database/runner
database-conformance path/to/directory
```

A directory declaring `runner: database-conformance` gets the same wiring from
plain `otel-conformance` and from `pytest`. See the
[conformance directory format](../../runner/README.md). Docker and a running
daemon are required.

Each package selects a registered backend selector in `conformance.yaml`:

```yaml
runner: database-conformance
runner_config:
  backend: postgresql
```

`runner_config` must contain a string key `backend`, and may set `host` to
`localhost` or `127.0.0.1` (default). Containers always bind Docker ports to
`127.0.0.1`; setting `host: localhost` passes `localhost` as `DATABASE_HOST`
so scenarios can distinguish `server.address` from `network.peer.address`. The
authoritative selector-to-factory and semantic-convention registration is in
[`_registry.py`](src/database_conformance/_registry.py). A session starts one
container, waits for its declared readiness check, applies any declared
initialization, and removes the container when the session closes. Workloads
normally create or verify their own data. See the
[HBase](../../../scenarios/database/java/hbase/README.md#fixtures-and-workload) and
[MongoDB](../../../scenarios/database/java/mongodb/README.md) notes for their
fixture requirements.

Backend readiness timeouts default to 60 seconds unless the backend specifies
a different value. Set `OTEL_CONFORMANCE_DATABASE_STARTUP_TIMEOUT` in the
runner's environment to override any backend's default:

```sh
OTEL_CONFORMANCE_DATABASE_STARTUP_TIMEOUT=240 database-conformance path/to/directory
```

The shared container lifecycle reads this value, not `conformance.yaml` or the
workload environment. It must be a finite positive number of seconds; invalid
values produce a warning and use the backend's default.

See the [MySQL](../../../scenarios/database/java/mysql/README.md),
[Cassandra](../../../scenarios/database/java/cassandra/README.md#container-and-connection), and
[Oracle](../../../scenarios/database/java/oracle/README.md) scenario notes for
backend-specific startup defaults, container setup, and connection settings.

Conformance packages can use these common runner variables in setup and
scenario environment declarations:

| Variable            | Value                                        |
| ------------------- | -------------------------------------------- |
| `DATABASE_HOST`     | Loopback address published by Docker         |
| `DATABASE_PORT`     | Published host port                          |
| `DATABASE_NAME`     | Test database name or logical database index |
| `DATABASE_USER`     | Test user                                    |
| `DATABASE_PASSWORD` | Test-only password                           |

Connection fields let each language construct its native client configuration.
Packages using indexed SQL contracts select a contract under
[`contracts/`](../sql-test-client/contracts) using `scenario_contract`. The
generic conformance runner injects only the selected contract entry's `action`
into the scenario process. Named telemetry-only contracts, such as
[R2DBC's](../../../scenarios/database/java/shared/postgresql/r2dbc/README.md), instead
declare a run command for each scenario.
Backend-specific initialization and connection details for Elasticsearch are in
its [scenario notes](../../../scenarios/database/java/elasticsearch/README.md).

The classifier recognizes registered semantic-convention systems only on
`CLIENT` spans and only when their client span type exists in the resolved
coverage registry. It uses `db.system.name` or, when that key is absent, the
legacy `db.system` to identify the span type. Only attributes actually emitted
count toward coverage. The system identifiers and span types are defined
alongside backend construction in [`_registry.py`](src/database_conformance/_registry.py).

[database]: https://opentelemetry.io/docs/specs/semconv/db/
