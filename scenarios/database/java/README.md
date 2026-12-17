# Database conformance scenarios in Java

Java scenarios share workloads and launchers under `shared/`. For a new project
tied to one backend and client, use `shared/<system>/<client>/`. For projects
shared across backends, such as JDBC, use `shared/<client>/`.
When adding a new Gradle project, list it in
[`settings.gradle.kts`](settings.gradle.kts).
Scenarios that reuse an existing project do not need their own entry.
Build all Java database projects from the repository root with:

```sh
scenarios/database/java/gradlew --project-dir scenarios/database/java build
```

JDBC packages use the shared SQL workload and its
[backend-specific action and telemetry contracts](../../../tools/database/sql-test-client/README.md).
Their shared launchers exercise either the OpenTelemetry Java agent or JDBC
library instrumentation. A package directory holds its conformance
configuration, so another client can reuse the workload without duplicating
JDBC code.

R2DBC packages share a reactive workload with Java-agent and standalone library
launchers. Its [workload guide](shared/postgresql/r2dbc/README.md) documents the named
operations and separate PostgreSQL telemetry contract.

Vert.x SQL runs the same direct and prepared PostgreSQL queries with the
[Java agent](postgresql/vertx-sql/opentelemetry-javaagent) or
[native Vert.x tracing](postgresql/vertx-sql/native). The native launcher uses
`io.vertx:vertx-opentelemetry` with `TracingPolicy.ALWAYS` so queries start
spans without a parent span or Java agent.

Redis clients reuse a common workload and can be run with Java-agent or supported
library instrumentation. The
[Redis workload guide](shared/redis/README.md) documents its commands,
connection settings, connection tests, and client-specific telemetry.
SQL Server's container and JDBC prerequisites are documented in its
[scenario notes](sql_server/README.md).
Cassandra's workload and supported instrumentation modes are
documented in its [scenario notes](cassandra/README.md).
Oracle's container, JDBC runtime, and workload requirements are documented in
its [scenario notes](oracle/README.md).

The [Elasticsearch scenario notes](elasticsearch/README.md) describe the latest
Java API Client, its native instrumentation, and its search workload.
MySQL's container setup and Connector/J telemetry settings are documented in its
[scenario notes](mysql/README.md).

The [ClickHouse Java Client v2 packages](clickhouse/client-v2) use the pinned
client version with either the Java agent or the client's native OpenTelemetry
span recorder.

HBase's shared workload exercises the latest stable client's native telemetry,
without the Java agent. Its [scenario notes](hbase/README.md) link to recorded
results and cover SDK integration, Java toolchains, and fixture requirements.
The package is `hbase/hbase-client/native`; its launcher and workload live under
`shared/hbase/hbase-client/`.

MongoDB covers the latest stable synchronous and Reactive Streams drivers
with both Java-agent and published standalone library instrumentation. Its
[workload guide](shared/mongodb/README.md) and
[backend notes](mongodb/README.md) describe commands, connection settings, and
bootstrap.

The Couchbase Java-agent package uses v3 preview mode. The
[native package](couchbase/java-client/native) uses the Couchbase SDK's
OpenTelemetry tracing module with the runner-configured SDK and the same KV
workload and fixture. The fixture requires free loopback ports 8091, 8092, and
11210.

## Running a package

Set `JAVA_HOME` to a JDK 25 installation, install the
[pinned Weaver release](../../../tools/runner/README.md), and make sure Docker
is running. The runner starts and removes the backend container for you.

Install the runner and Java support, then run one package from the repository
root:

```sh
pip install -e tools/runner -e tools/database/runner -e tools/java
otel-conformance path/to/package
```

Replace `path/to/package` with the directory containing `conformance.yaml`.
