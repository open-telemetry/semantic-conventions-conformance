# MySQL JDBC scenarios

The database runner selects MySQL with `runner_config.backend: mysql` and starts
a pinned official MySQL container. It applies the
[scenario schema](../../../../tools/database/runner/src/database_conformance/mysql.sql)
before measured processes start. The schema creates the workload's empty table
and stored procedure without seeding rows. MySQL has a 120-second startup
timeout; `OTEL_CONFORMANCE_DATABASE_STARTUP_TIMEOUT` overrides it.

The Java-agent and JDBC-library modes use Connector/J with
`openTelemetry=DISABLED`, while the native package uses
`openTelemetry=REQUIRED` and initializes the scenario SDK without either of
those instrumentations. Each SQL operation's action and
expected telemetry live together in the
[MySQL contract](../../../../tools/database/sql-test-client/contracts/mysql.yaml);
native telemetry expectations are overridden in the native package.

Run the packages from the repository root after installing the
[runner and Java support](../README.md):

```sh
otel-conformance scenarios/database/java/mysql/jdbc/opentelemetry-javaagent
otel-conformance scenarios/database/java/mysql/jdbc/opentelemetry-library
otel-conformance scenarios/database/java/mysql/jdbc/native --report-only
```
