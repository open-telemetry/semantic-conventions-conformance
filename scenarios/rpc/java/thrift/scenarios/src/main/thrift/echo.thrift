namespace java io.opentelemetry.conformance.rpc.thrift

service Echo {
  string success(1: string request)
  string failure(1: string request)
}
