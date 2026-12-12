# HBase conformance scenarios

The latest stable `org.apache.hbase:hbase-client` runs the shared workload with
HBase's own OpenTelemetry instrumentation against a matching fixture. No Java
agent or external HBase instrumentation is attached. The client and
fixture are pinned to 3.0.0, the highest stable release in
[Maven Central](https://repo.maven.apache.org/maven2/org/apache/hbase/hbase-client/maven-metadata.xml)
and an [official Apache distribution](https://downloads.apache.org/hbase/3.0.0/).
Fixture versions and Apache SHA-512 checksums in the
[backend](../../../../tools/database/runner/src/database_conformance/_hbase.py)
are updated together with the client.

Make sure Docker is running and the fixture's fixed loopback ports are free:
16000 (master) and 16020 (region server). Run only one HBase conformance
package per host at a time.

Run the package from the repository root:

```sh
pip install -e tools/runner -e tools/database/runner -e tools/java
otel-conformance scenarios/database/java/hbase/hbase-client/native
```

Strict runs fail on semantic findings. Add `--report-only` to report them as
warnings, as CI does. Workload crashes and hard contract mismatches (such as
missing spans, incorrect required attributes, or unexpected events) fail in
both modes.

## Native SDK integration

The [native launcher](../shared/hbase/hbase-client/native/src/main/java/HbaseNativeScenario.java) initializes
the repository's `ScenarioSdk` before opening an HBase connection. SDK
autoconfiguration registers its result as `GlobalOpenTelemetry`, which HBase's
`TraceUtil.getGlobalTracer()` uses with scope `org.apache.hbase` and client version
`3.0.0`. The runner supplies a fresh OTLP endpoint for each measured process.

The workload closes its table and connection before the SDK flushes traces,
logs, then metrics and shuts down. Log export is disabled.

To check the prepared native classpath, inspect `lib/` under
`scenarios/database/java/build/scenario-runtime/shared-hbase-hbase-client-native/`.
It contains HBase 3.0.0, the OpenTelemetry SDK, and the OTLP exporter, but no
agent or external HBase instrumentation. The sibling
`agent/otel-conformance-agent-control.jar` is not on the classpath and is
unused by the native run.

## Java toolchains

CI uses Java 25 for the Gradle build. The HBase workload, launcher, and shared
`scenario-support` and `scenario-sdk` projects select Java 21 toolchains.
Gradle provisions that JDK when needed, and prepared HBase runtimes record
Java 21. Other database projects retain the Java 25 default.

HBase 3 requires Java 17 or later. Its Hadoop 3.4 dependencies run on the
Java 21 toolchain used by the conformance package.

## Fixtures and workload

Each session builds a local image from a SHA-512-verified Apache HBase binary
distribution and a digest-pinned Eclipse Temurin Java 25 base.
It starts the matching server, waits until listing namespaces succeeds on the
initialized master, then applies the
[initialization script](../../../../tools/database/runner/src/database_conformance/hbase.rb).
The script creates namespace `conformance`, table `items`, column family `data`,
and one row with key `seed` and `data:name=seed`. The session removes both its
container and local image on close. Startup failures include container logs.

ZooKeeper uses port 2181 only inside the container. The runner supplies
`DATABASE_HOST` and `DATABASE_PORT` as `HBASE_BOOTSTRAP_SERVERS` for the client's
RPC connection registry on the master port. These fixtures use no client
authentication.

The [shared workload](../shared/hbase/hbase-client/scenarios) imports no OpenTelemetry code.
Each operation runs in a separate process:

| Scenario | HBase client call | Workload |
| --- | --- | --- |
| `get` | `Table.get` | Verify the seeded row's value |
| `put` | `Table.put` | Write `put-row` with `data:name=put-value` |
| `scan` | `Table.getScanner` | Require at least one row |
| `batch` | `Table.batch` | Write two rows and reject per-row errors |
| `error` | `Table.get` | Require `TableNotFoundException` for `conformance:missing` |

The error scenario accepts only the missing-table exception from the Get.
Unexpected success, other request failures, and resource cleanup failures fail
the workload.

## Contracts and coverage

The [HBase telemetry contract](../../contracts/hbase.yaml) checks that the
workload emits native telemetry. Weaver independently checks that telemetry
against the semantic conventions. The runner's registry
maps backend selector `hbase` to system `hbase` and client span type
`db.hbase.client`.

Each scenario requires exactly one native CLIENT span for GET, PUT, SCAN, or
BATCH on `conformance:items`, or a failed GET on `conformance:missing`. It checks
the native `db.name=conformance` and
`db.connection_string=127.0.0.1:16000`, plus scope `org.apache.hbase` with a
version. The BATCH span must identify PUT operations. The batch contract also
checks the stable operation name and batch size from the
[HBase semantic conventions](https://github.com/open-telemetry/semantic-conventions/blob/v1.45.0/docs/db/hbase.md)
as semantic expectations. The missing-table contract does not require
`db.response.status_code`.

Metadata-table scans, native RPC CLIENT spans, and INTERNAL connection and
region-lookup spans are recognized without fixed counts because initialization
can perform additional lookups. The contract declares no metrics or log events.
SDK self-metrics such as `queueSize` are not workload telemetry and are not
required. Matching native attributes does not waive their semantic
violations or classify them as stable database coverage.

## Results

No native findings are waived or filtered out. The package reuses the shared
Java Weaver configuration for SDK infrastructure findings only.
See the committed [coverage and findings](hbase-client/native/data.json).
Raw per-workload reports are written under
`hbase-client/native/output/weaver-reports/` when running the command above.
