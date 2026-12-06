# Armeria HTTP conformance scenarios

Armeria has four isolated OpenTelemetry packages: client and server coverage
for both the Java agent and explicit library instrumentation. Client and
server stay separate because coverage reduces everything a package emitted,
so combining them could hide a client span in a server run.

The Gradle project paths follow the directories, so a `conformance.yaml` names
`armeria:opentelemetry-javaagent` and a second library's own projects cannot be
confused with it. See the [Java build and run instructions](../README.md).

The traffic is shared because both mechanisms measure the same Armeria
behavior. Bootstrap and runtime classpaths are not: the agent launchers use
plain Armeria and attach the agent, while the library launchers use the shared
[`scenario-sdk`](../../../../tools/java/scenario-sdk) project for SDK lifecycle
and install their framework-specific decorators. The `obi` launchers use
neither: they wait at
[`otel-conformance-obi`](../../../../tools/obi)'s gate and are instrumented from
outside. The version-pinned Gradle build is rooted at `java/`, which also pulls
in the projects under [`tools/java`](../../../../tools/java) that any domain's
scenarios share.
