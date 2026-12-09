# Database conformance scenarios

Database instrumentation is checked against the
[database semantic conventions][database] and recorded as committed coverage.
The [database runner](../../tools/database/runner/README.md) starts and prepares
the selected backend before measured processes run.

Scenario packages are organized by language and client. Reusable workloads and
launchers live in each language's `shared/` directory; instrumentation-specific
conformance configuration and coverage live in package directories. Language
helpers and backend-specific workload contracts live under
[`tools/database/`](../../tools/database/).

The shared SQL contract keeps each backend's action beside its generic telemetry
expectations. The action is passed to a language helper as JSON, which translates
it to the client API. See the
[SQL workload and contract conventions](../../tools/database/sql-test-client/README.md).
Redis uses named workloads and records client-specific telemetry in its
[shared workload guide](java/shared/redis/README.md).
Cassandra's client, operations, and connection settings are documented
in its [scenario notes](java/cassandra/README.md).
HBase's native telemetry, workloads, and conformance gaps are documented in
its [scenario notes](java/hbase/README.md).
MongoDB's [workload guide](java/shared/mongodb/README.md) describes the shared
commands and telemetry expectations across its synchronous and Reactive Streams
driver APIs.
R2DBC also uses named workloads, with a separate PostgreSQL telemetry contract.
See its [reactive workload guide](java/shared/r2dbc/README.md).
Elasticsearch's latest Java API Client uses its native instrumentation and a
search workload, described in the
[Elasticsearch scenario notes](java/elasticsearch/README.md).

## Running a package

See the [Java run instructions](java/README.md#running-a-package) for runner
installation, Docker prerequisites, and package commands.

Stable database semantic conventions are opted into by Java-agent and library
scenarios because those instrumentations
otherwise emit legacy database attributes during the migration period. Native
HBase telemetry is measured as emitted, including its legacy attributes.

[database]: https://opentelemetry.io/docs/specs/semconv/db/
