# RPC conformance scenarios

The grpc-java and Armeria gRPC workloads each make one successful unary echo
call and one unary call that returns `INVALID_ARGUMENT`. The measured client
or server runs separately from its uninstrumented peer.

See [Java RPC scenarios](java/README.md) for running the gRPC workloads.
