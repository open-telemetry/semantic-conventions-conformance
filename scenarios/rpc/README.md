# RPC conformance scenarios

The gRPC workload makes one successful unary echo call and one unary call
that returns `INVALID_ARGUMENT`. The Dubbo workload makes one successful echo
call and one call that returns a service exception over the native Dubbo
protocol. For both workloads, the measured client or server runs in a separate
JVM from its uninstrumented peer.

See [Java RPC scenarios](java/README.md) for how to run the workloads.
