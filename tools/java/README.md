# Java conformance scenarios

Everything a JVM scenario shares: the build logic every Java build reuses, the
support every scenario needs whatever domain it measures, and the command that
builds and runs one.

```text
scenarios/<domain>/java/      a domain's Gradle build root — wrapper, settings, versions
tools/java/gradle-plugins/    the convention plugins, as an included build
tools/java/scenario-support/  what a scenario needs before any telemetry
tools/java/scenario-sdk/      the SDK a library-instrumentation scenario owns
tools/java/agent-control/     the extension controlling an agent-owned SDK
tools/java/src/               `otel-conformance-java`, the launcher
tools/java/tests/             the launcher's tests
```

## A build root per domain

A domain's Java scenarios are one Gradle build, rooted at its own
`scenarios/<domain>/java`, including
[`scenarios/http/java`](../../scenarios/http/java) and
[`scenarios/database/java`](../../scenarios/database/java). `otel-conformance-java`
finds it by searching upwards from the scenario directory for
`settings.gradle.kts`, so a scenario file says nothing about how deep it is
nested. Within a build, projects are grouped by the library they instrument,
so `:armeria:scenarios` and `:armeria:opentelemetry-javaagent` sit beside the
Armeria scenario packages themselves.

What is not per domain is the build logic. [`gradle-plugins/`](gradle-plugins)
is an included build rather than a `buildSrc`, so a second domain's build root
reuses it instead of restating any of it:

- `otel-conformance.java-conventions` — toolchain, encoding, Spotless, JUnit,
  and Error Prone. Style is the formatter's job, so only Error Prone's own
  errors fail a build here: the patterns that are bugs rather than taste.
- `otel-conformance.scenario-launcher` — the `javaAgent` configuration and
  `prepareRuntime`, applied only by the projects that are scenario entry
  points. Which projects those are is therefore visible in the build files.

The projects under `tools/java` are shared the same way: a build root includes
them by directory, so both a `scenario-support` and a domain's own framework
projects sit in one project list.

The HTTP and SQL test clients are shared Gradle subprojects. Run their tasks
with the wrapper from the domain build that includes them.

Java 25 is the Gradle build, compiler, application bytecode, test and default
scenario-runtime baseline. Set `JAVA_HOME` to a JDK 25 installation for
`prepare`. To use a different Java version for a scenario, configure its
framework and launcher projects:

```kotlin
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(27)
    }
}
```

Both builds use the Foojay toolchain resolver, so Gradle downloads a missing
JDK automatically. CI installs only Java 25 for the build JVM and lets Gradle
provision additional JDKs required by scenario toolchains. `JAVA_HOME` stays
on Java 25.

Versions are pinned in a build root's `gradle/libs.versions.toml`. The Java
agent and the instrumentation BOM are one release published under two
coordinates, so a catalog is what keeps them from drifting apart and having the
agent scenarios measure a different instrumentation from the library ones.

## What a scenario shares

[`scenario-support/`](scenario-support) carries no OpenTelemetry dependency at
all, which is the point: an agent scenario's classpath must hold the agent's
instrumentation and nothing else, so what every scenario needs — the runner's
environment, and the driver's shutdown protocol — cannot live beside the SDK.
Its `ScenarioLauncher` is the scenario side of
[`otel-conformance-obi`](../obi)'s gate: when `OTEL_CONFORMANCE_GATE` is set,
it waits at the gate before it calls the scenario's `main`, so an OBI package
runs the shared workload class directly.

[`scenario-sdk/`](scenario-sdk) is the other half: SDK autoconfiguration, the
OTLP exporter, and shutdown, for scenarios measuring explicit library
instrumentation. A framework's launch project supplies only its own decorators.
Agent launch projects do not depend on it, so those jars never reach a runtime
that is meant to be measuring the agent.

Both SDK paths use the same pre-shutdown order: start trace and log flushes,
await both, flush metrics, then let normal SDK and process shutdown continue.
The 15-second budget is shared across the flush phases. A timeout or failed
flush fails the scenario.

For agent scenarios, return from the scenario's `main` so the shared launcher can
flush the agent's telemetry. If background threads would keep the JVM alive,
call `ScenarioLifecycle.exitAfterFlush()` and return rather than calling
`System.exit`.

If a run reports `the Java agent did not register its flush control`, check
the agent's startup logs and the prepared runtime's
`agent/otel-conformance-agent-control.jar`. If the runtime is incomplete or
stale, rerun `otel-conformance-java prepare <project>` before retrying.

For the standard Java SDK and exporter finding filters in HTTP and database
scenarios, point `weaver.config` at the [shared Weaver configuration](weaver.toml)
instead of copying the filters into a domain.

## `otel-conformance-java`

Builds and runs a JVM conformance scenario, so no `conformance.yaml` restates
how Java is built. A scenario names its Gradle project and main class; the
prepared runtime determines whether to attach an agent.

When `run` attaches the Java agent, it defaults automatic JUL, Logback,
Log4j, and JBoss LogManager log capture and JVM runtime telemetry to off.
Application logging, log correlation, and export of explicitly emitted OpenTelemetry
records remain available. To exercise one of these instrumentations, set its
`OTEL_INSTRUMENTATION_*_ENABLED` value in the scenario's `env`, for example
`OTEL_INSTRUMENTATION_LOGBACK_APPENDER_ENABLED: "true"`.

```yaml
setup: otel-conformance-java prepare armeria:opentelemetry-javaagent

scenarios:
  server:
    run: otel-conformance-java run armeria:opentelemetry-javaagent io.opentelemetry.conformance.http.armeria.ArmeriaServerScenario
```

The project is a Gradle path, so everything belonging to one instrumented
library can be grouped under it and two libraries can each have a `javaagent`
project without colliding.

Pass the main class's fully qualified name. Some launcher entry points sit in
the default package, so their names are unqualified.

`prepare` invokes the committed Gradle wrapper's `prepareRuntime`, which syncs
the resolved classpath and the Java agent into the build root's
`build/scenario-runtime/<project>`, with the path flattened to one directory
name. That is under the build root rather than under each project, so where a
Gradle project sits on disk is the build's business and not something the
launcher has to know.

`prepareRuntime` also writes `java-runtime.json` beside `lib` and `agent`. It
records the absolute Java executable path and language version selected by
the project's Gradle toolchain, and whether its `javaAgent` configuration
requires an agent. `run` uses that executable, independent of the current
`JAVA_HOME` or `PATH`, and attaches the agent and flush control when required.
Missing or invalid metadata, an unavailable executable, or missing required
agent JARs fails with guidance to prepare again. These are local
prepared runtimes, not portable distributions: prepare again after moving the
checkout or moving or removing a JDK.

`run` executes the selected JVM directly rather than through Gradle, so the scenario
inherits the fresh OTLP endpoint the runner injected instead of whatever a
long-lived Gradle daemon started with.

Everything after the main class reaches the scenario verbatim, including
arguments that begin with `-`.
