# Java RPC scenarios

Run the Java gRPC agent or library instrumentation, selecting `client` or
`server`, from the repository root:

```sh
pip install -e tools/runner -e tools/rpc/runner -e tools/java
otel-conformance scenarios/rpc/java/grpc/opentelemetry-javaagent/client
otel-conformance scenarios/rpc/java/grpc/opentelemetry-library/server
```

For Armeria gRPC, select `client` or `server` under the Java agent scenario:

```sh
otel-conformance scenarios/rpc/java/armeria-grpc/opentelemetry-javaagent/client
otel-conformance scenarios/rpc/java/armeria-grpc/opentelemetry-javaagent/server
```

Install Weaver and use JDK 25 as described in [Java tooling](../../../tools/java/README.md).
The Gradle wrapper prepares the selected runtime on the first run.
