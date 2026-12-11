# PostgreSQL R2DBC workload

PostgreSQL R2DBC packages run one reactive workload through the OpenTelemetry
Java agent or `opentelemetry-r2dbc-1.0` library instrumentation. The
`shared:postgresql:r2dbc:scenarios` project owns the SQL and has no OpenTelemetry
dependency. Both launchers create the same PostgreSQL `ConnectionFactory`; the
library launcher wraps it with the instrumentation.

Each operation is a named scenario in
[`contracts/postgresql-r2dbc.yaml`](../../../../contracts/postgresql-r2dbc.yaml):

| Scenario | Workload |
| --- | --- |
| `statement` | Run a plain `Statement` and verify `SELECT count(*) >= 0 FROM conformance.items` returns true. |
| `bind` | Bind `-1` to `$1` in `SELECT name FROM conformance.items WHERE id = $1` and verify no rows return. |
| `batch` | Execute two inserts through `Batch` and verify they update two rows. |
| `stored_procedure` | Execute `CALL conformance.noop()` through `Statement`. |
| `error` | Query `conformance.missing_items` and handle only PostgreSQL SQLSTATE `42P01`. |

The workload consumes results before closing the connection. The runner owns
the PostgreSQL container and schema initialization; each measured process only
connects and executes its selected operation. Connection pooling, transactions,
and cancellation are not covered.

## Contract and connection settings

The contract contains telemetry expectations only. Unlike the shared SQL
contracts, it does not inject an `action` object. Each package declares a run
command for every named operation. The separate contract checks R2DBC-specific
namespace and bind-marker attributes. For the handled error, it uses the
workload's SQLSTATE for the required `error.type` and the semantic expectation
for `db.response.status_code`.

Packages construct `R2DBC_URL`, `R2DBC_USER`, and `R2DBC_PASSWORD` from the runner's
`DATABASE_HOST`, `DATABASE_PORT`, `DATABASE_NAME`, `DATABASE_USER`, and
`DATABASE_PASSWORD`. Both modes opt into stable database semantic conventions.

## Telemetry differences

- R2DBC records `db.namespace: conformance`, while JDBC records
  `conformance|conformance`. The workload does not configure a schema option,
  and the R2DBC instrumentation takes the namespace from the `DATABASE`
  connection option.
  [PostgreSQL semantic conventions](https://opentelemetry.io/docs/specs/semconv/db/postgresql/)
  allow a database-only namespace when the schema is unavailable, so this
  difference alone is not a semantic-convention violation.

See the recorded coverage and findings for the
[Java agent](../../../postgresql/r2dbc/opentelemetry-javaagent/data.json) and
[library instrumentation](../../../postgresql/r2dbc/opentelemetry-library/data.json).

## Running the packages

From the repository root, with Docker installed and running:

```sh
pip install -e tools/runner -e tools/database/runner -e tools/java
otel-conformance scenarios/database/java/postgresql/r2dbc/opentelemetry-javaagent
otel-conformance scenarios/database/java/postgresql/r2dbc/opentelemetry-library
```
