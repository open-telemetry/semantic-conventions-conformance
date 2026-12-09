# Redis workload

Every Redis client runs the same workload with the same keys, values, and
plain-string encoding in logical database zero:

| Scenario   | Workload                                                                                                           |
| ---------- | ------------------------------------------------------------------------------------------------------------------ |
| `set_get`  | Set `conformance:value` to `value`, then get and verify it.                                                        |
| `pipeline` | Queue `SET conformance:pipeline:1 first` and `SET conformance:pipeline:2 second`, then get and verify both values. |
| `error`    | Set `conformance:error` to `not-a-list`, then run `LPUSH conformance:error value` and verify `WRONGTYPE`.          |

Rediscala also runs a `transaction` scenario that sets and gets a key inside
one `MULTI` transaction.

The Vert.x Redis client uses `batch` for its pipeline and runs with only the
Java agent's `vertx-redis-client` instrumentation enabled.

The named scenario contracts live in
[`scenarios/database/contracts`](../../../contracts). They include telemetry
from connection-startup commands, except for Jedis: its scenario turns off
protocol negotiation and `CLIENT SETINFO`, so it sends neither `HELLO` nor
`CLIENT SETINFO`. Unlike the SQL workloads, Redis launchers select a named
workload rather than consume an `action` object.

## Connection settings

Launchers use `DATABASE_HOST`, `DATABASE_PORT`, `DATABASE_NAME`,
`DATABASE_USER`, and `DATABASE_PASSWORD`. Here `DATABASE_NAME` is the Redis
logical database index; an empty password disables authentication. The runner
provides database zero and the `default` user without authentication.

## Connection tests

Connection tests require Docker and prepared scenario runtimes. Clients whose
runtimes have not been prepared are skipped locally. Linux CI prepares the
runtimes and requires all 18 database-selection and authentication cases to run
without skips.
