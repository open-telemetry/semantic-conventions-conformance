# HTTP conformance test client for Java

`HttpContract` reads the [shared contract](../contract.yaml),
`HttpServerWorkload.respond` looks up answers for any JVM framework, and
`HttpClientWorkload.drive` sends the one selected request.

The build copies `contract.yaml` onto the classpath as
`otel-http-contract.yaml`, so callers do not need a separate runtime copy.
Client processes wait 100 milliseconds for asynchronous instrumentation
callbacks before exiting.

The unit tests drive both client and server halves against each other. Run
them through the [Java HTTP build](../../../../scenarios/http/java/README.md)
with the `:http-test-client:test` Gradle task.
