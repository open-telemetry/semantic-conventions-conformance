# Oracle JDBC scenarios

The database runner starts a pinned Oracle Database Free `slim-faststart`
container and waits for `healthcheck.sh`. Startup allows three minutes by
default; set `OTEL_CONFORMANCE_DATABASE_STARTUP_TIMEOUT` to a finite positive
number of seconds in the runner's environment to override it.

The runner creates the `conformance` application user in `FREEPDB1` and applies
the [scenario schema](../../../../tools/database/runner/src/database_conformance/oracle.sql)
once, before measured processes start. Each session uses a fresh container
without reused volumes. The schema creates an empty table and a no-op stored
procedure. SQL*Plus exits with failure on SQL or operating-system errors.

The JDBC instrumentation modes use the `ojdbc11` driver. The Java agent uses
`jdbc:oracle:thin:@//host:port/FREEPDB1`; JDBC library instrumentation uses
`jdbc:otel:oracle:thin:@//host:port/FREEPDB1`.

The `oracle/jdbc/oracle-observability` package measures Oracle's
[`ojdbc-provider-observability`](https://github.com/oracle/ojdbc-extensions/tree/v1.1.0/ojdbc-provider-observability)
without the Java agent or standalone JDBC instrumentation. Its dedicated
launcher initializes the SDK for the provider's global OpenTelemetry API,
enables the `OTEL` tracer and sensitive data, and selects stable database
conventions. Sensitive data enables SQL text, which can include unredacted
literals; use only the fixture's test data. The JDBC URL selects
`observability-trace-event-listener-provider`.

The provider traces database roundtrips, including authentication and logoff;
the batch issues two query roundtrips. It does not emit the JDBC duration metric
in this workload. Run the package with `--report-only` to collect the observed
semantic findings:

```sh
otel-conformance scenarios/database/java/oracle/jdbc/oracle-observability --report-only
```

The [Oracle contract](../../../../tools/database/sql-test-client/contracts/oracle.yaml)
defines direct and prepared queries, a two-insert batch, and a stored-procedure
call. The direct query uses `CASE` to return a number rather than a SQL boolean,
and the procedure uses native SQL, `CALL conformance.noop()`.
Expected telemetry uses `db.system.name=oracle.db`.

The [pinned Oracle semantic conventions][oracle-semconv] define `db.namespace`
as `DB_UNIQUE_NAME`, which is `FREE` in this fixture, not the PDB or service name
`FREEPDB1`. Instrumentation may omit it if obtaining it requires an additional
network call. The Java agent and JDBC library emit the lowercase service name
`freepdb1`, which does not satisfy this definition. The Oracle provider does
not emit `db.namespace` in this workload. Both the shared contract and the
provider's expectations use `{if_present: FREE}` so an incorrect value is
recorded as a semantic finding without requiring an extra lookup.

[oracle-semconv]: https://github.com/open-telemetry/semantic-conventions/blob/v1.45.0/docs/db/oracledb.md
