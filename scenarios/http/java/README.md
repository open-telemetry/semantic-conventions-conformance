# HTTP conformance scenarios in Java

Java HTTP instrumentations, measured against
[the shared HTTP contract](../../../tools/http/test-client/contract.yaml).

Each `<library>/scenarios` project contains the workload. Its sibling
instrumentation projects launch that workload. The dependency versions are
pinned in [`gradle/libs.versions.toml`](gradle/libs.versions.toml).

`opentelemetry-javaagent` projects attach the full Java agent and launch the
shared workload main directly.
`opentelemetry-library` projects initialize the SDK and install one explicit
library instrumentation. `obi` projects install nothing: they run the
workload class itself, which waits at
[`otel-conformance-obi`](../../../tools/obi)'s gate, and OBI instruments them
from outside.

OBI can read route templates from the Spring annotations on the classpath, so
the Spring WebFlux and Spring Web MVC `obi` packages may report the declared
routes. For the other servers here, OBI does not read the routes declared in
code, including the `/users/*` and `/status/*` mappings in Tomcat and Grizzly.
See the [shared OBI configuration](../../../tools/obi/README.md#configuration)
for what spans and metrics report when OBI doesn't know the route.

## Running one

Run a package from the repository root:

```sh
pip install -e tools/runner -e tools/http/runner -e tools/http/mock-server \
  -e tools/http/test-client/python -e tools/java -e tools/obi
otel-conformance scenarios/http/java/okhttp/opentelemetry-javaagent/client
otel-conformance scenarios/http/java/akka-http/opentelemetry-javaagent/client
otel-conformance scenarios/http/java/pekko-http/opentelemetry-javaagent/client
otel-conformance scenarios/http/java/spring-web/opentelemetry-javaagent/client
otel-conformance scenarios/http/java/spring-webmvc/opentelemetry-javaagent/server
otel-conformance scenarios/http/java/tomcat/opentelemetry-javaagent/server
otel-conformance scenarios/http/java/okhttp/opentelemetry-library/client
otel-conformance scenarios/http/java/servlet/opentelemetry-library/server
otel-conformance scenarios/http/java/helidon/native/server
otel-conformance scenarios/http/java/vertx-http-client/native/client
otel-conformance scenarios/http/java/tomcat/obi/server
otel-conformance scenarios/http/java/okhttp/obi/client
```

The Helidon `native` server uses Helidon WebServer's observe-tracing feature
and its OpenTelemetry tracing provider.
The Vert.x `native` client uses `io.vertx:vertx-opentelemetry` without the
Java agent. `TracingPolicy.ALWAYS` starts a trace for each standalone request.

For Armeria, choose the package and append the side you want to run:

| Package under `scenarios/http/java/` | Sides |
| --- | --- |
| `armeria/opentelemetry-javaagent` | `client`, `server` |
| `armeria/opentelemetry-library` | `client`, `server` |
| `armeria/obi` | `client`, `server` |

An `obi` package runs only on Linux with BTF, as root or with passwordless
`sudo`; see [`otel-conformance-obi`](../../../tools/obi).
Servlet has no `obi` package because OBI's Java agent injection can deadlock
at startup ([open-telemetry/opentelemetry-ebpf-instrumentation#4244](https://github.com/open-telemetry/opentelemetry-ebpf-instrumentation/issues/4244)).

Every Java package is built and started the same way, so
[`otel-conformance-java`](../../../tools/java) holds the toolchain.

Register each side you measure in `client/conformance.yaml` or
`server/conformance.yaml`. Specify the Gradle launch project and main class there.
CI discovers those files, not the classes Gradle builds.

`otel-conformance-java prepare` uses the committed wrapper and version-pinned
dependency declarations to copy the resolved classpath and Java agent into
`build/scenario-runtime/` under this build root. Its measured `run` is a direct
`java` process, not Gradle, so every scenario inherits the fresh OTLP endpoint
injected by the runner instead of a daemon's older environment.
