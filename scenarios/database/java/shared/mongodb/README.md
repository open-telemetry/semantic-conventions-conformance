# MongoDB workload

The synchronous and Reactive Streams drivers each run
the same operations through Java-agent and published `opentelemetry-mongo-3.1`
library instrumentation. Workload projects perform database operations without
importing OpenTelemetry; launcher projects configure instrumentation.

| Scenario | MongoDB command |
| --- | --- |
| `find` | `find` by `_id` |
| `update` | `updateOne` by `_id` |
| `delete` | `deleteOne` by `_id` |
| `aggregate` | one-stage `$match` aggregation |
| `error` | `find` with an unknown `$invalid` filter operator |

All four packages share named telemetry expectations in the
[MongoDB contract](../../../contracts/mongodb.yaml).
Package configurations declare only their run commands. Each expectation also
accounts for the driver's `endSessions` command when the client closes.

MongoDB semantic conventions do not define `db.query.text` or `db.query.summary`
on spans. The contract does not require them or reject extra attributes.

The error workload requires a `MongoQueryException` with server code `2`
and the unknown-operator message. Unexpected success or unrelated failures fail
the scenario. This command reaches `commandFailed`; duplicate-key writes can
instead reach `commandSucceeded` with `writeErrors` and no instrumentation error.
The contract requires `error.type: "2"` and uses the same server code as a
semantic expectation for `db.response.status_code`.

Java-agent runs also capture the driver's startup warning under
`org.mongodb.driver`.

See the recorded coverage and findings for the synchronous driver's
[Java agent](../../mongodb/sync/opentelemetry-javaagent/data.json) and
[library instrumentation](../../mongodb/sync/opentelemetry-library/data.json),
and the Reactive Streams driver's
[Java agent](../../mongodb/reactive/opentelemetry-javaagent/data.json) and
[library instrumentation](../../mongodb/reactive/opentelemetry-library/data.json).

Standalone library launchers pass the driver's configured seed addresses to
`MongoTelemetry.createCommandListener` so `server.address` and `server.port`
describe the same target as the Java-agent runs.

Both drivers use the latest stable client release, currently
[5.14.0](https://github.com/mongodb/mongo-java-driver/releases/tag/r5.14.0).
They share a version because they are released together.

See the [backend notes](../../mongodb/README.md) for connection settings,
bootstrap, and package commands.
