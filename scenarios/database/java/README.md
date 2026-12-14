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

Vert.x SQL uses a shared asynchronous workload and Java-agent launcher. The
PostgreSQL package uses the latest Vert.x PostgreSQL client and exercises a
direct query and a prepared query against the PostgreSQL fixture:

```sh
otel-conformance scenarios/database/java/postgresql/vertx-sql/opentelemetry-javaagent
```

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

Couchbase's Java SDK workload writes and reads a document in the default
collection. The managed single-node KV fixture requires loopback ports 8091,
8092, and 11210 to be free. This package enables Java agent v3 preview for
Couchbase telemetry. Run it with the Java agent using:

```sh
otel-conformance scenarios/database/java/couchbase/java-client/opentelemetry-javaagent
```

## Running a package

Set `JAVA_HOME` to a JDK 25 installation, install the
[pinned Weaver release](../../../tools/runner/README.md), and make sure Docker
is running. The runner starts and removes the backend container for you.

Install the runner and Java support, then run one package from the repository
root:

```sh
pip install -e tools/runner -e tools/database/runner -e tools/java
otel-conformance scenarios/database/java/postgresql/jdbc/opentelemetry-javaagent
otel-conformance scenarios/database/java/mongodb/sync/opentelemetry-javaagent --report-only
```
