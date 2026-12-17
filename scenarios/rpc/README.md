# RPC conformance scenarios

The grpc-java and Armeria gRPC workloads each make one successful unary echo
call and one unary call that returns `INVALID_ARGUMENT`. The Dubbo workload
makes one successful echo call and one call that returns a service exception
over the native Dubbo protocol. The JDK RMI workload makes a successful echo
call and a call that throws an application exception over loopback. The measured
client or server runs in a separate JVM from its peer. The RMI server needs
trace context from the client, so that peer runs the same agent with telemetry
export disabled.

See [Java RPC scenarios](java/README.md) for how to run the workloads.
