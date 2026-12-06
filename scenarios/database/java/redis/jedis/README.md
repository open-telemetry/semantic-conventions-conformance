# Jedis Redis conformance scenarios

Jedis runs the [shared Redis workload](../../shared/redis/README.md) with
Java-agent instrumentation. See the [Java database run instructions](../../README.md).

Jedis disables protocol negotiation and `CLIENT SETINFO`, so its workload
telemetry excludes connection-startup commands.
