# Java RPC scenarios

Run the Java gRPC, Dubbo, or Apache Thrift agent or library instrumentation, selecting
`client` or `server`, from the repository root. Apache Thrift source generation
requires Docker:

```sh
pip install -e tools/runner -e tools/rpc/runner -e tools/java
otel-conformance scenarios/rpc/java/grpc/opentelemetry-javaagent/client
otel-conformance scenarios/rpc/java/grpc/opentelemetry-library/server
otel-conformance scenarios/rpc/java/dubbo/opentelemetry-javaagent/client
otel-conformance scenarios/rpc/java/dubbo/opentelemetry-library/server
otel-conformance scenarios/rpc/java/thrift/opentelemetry-javaagent/client
otel-conformance scenarios/rpc/java/thrift/opentelemetry-library/server
```

For Armeria gRPC, select `client` or `server` under the Java agent scenario:

```sh
otel-conformance scenarios/rpc/java/armeria-grpc/opentelemetry-javaagent/client
otel-conformance scenarios/rpc/java/armeria-grpc/opentelemetry-javaagent/server
```

For JDK RMI, run the Java agent on either side:

```sh
otel-conformance scenarios/rpc/java/rmi/opentelemetry-javaagent/client --report-only
otel-conformance scenarios/rpc/java/rmi/opentelemetry-javaagent/server --report-only
```

Install Weaver and use JDK 25 as described in [Java tooling](../../../tools/java/README.md).
The Gradle wrapper prepares the selected runtime on the first run.
Dubbo uses IPv6 loopback and does not need a registry server.
