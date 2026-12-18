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

The Vert.x Redis client uses `batch` for its pipeline. The
[Java agent](../../redis/vertx/opentelemetry-javaagent) and
[native Vert.x tracing](../../redis/vertx/native) run the same commands.
The native launcher uses `io.vertx:vertx-opentelemetry` without a Java agent.
Both modes check connection setup spans when present, but only workload
commands have required span counts.

The named scenario contracts live in
[`scenarios/database/contracts`](../../../contracts). They include telemetry
from connection-startup commands where the instrumentation traces them.
Jedis turns off protocol negotiation and `CLIENT SETINFO`, so it sends neither
`HELLO` nor `CLIENT SETINFO`. Unlike the SQL workloads, Redis launchers select a
named workload rather than consume an `action` object.

## Connection settings

Launchers use `DATABASE_HOST`, `DATABASE_PORT`, `DATABASE_NAME`,
`DATABASE_USER`, and `DATABASE_PASSWORD`. Here `DATABASE_NAME` is the Redis
logical database index; an empty password disables authentication. The runner
provides database zero and the `default` user without authentication.

## Connection tests

With Docker running, install `pytest` and the
[runner and Java support](../../README.md#running-a-package). From the repository
root, run the `prepareRuntime` tasks under "Prepare Redis connection tests" in
the [runner checks workflow](../../../../../.github/workflows/runner-checks.yml),
then run:

```sh
python -m pytest tools/database/runner/tests/test_redis_clients.py
```

Tests for clients without prepared runtimes are skipped locally. Linux CI
prepares the runtimes and fails if it collects no Redis connection tests or
skips any of them.
