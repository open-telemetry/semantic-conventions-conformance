/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
import io.opentelemetry.conformance.database.redis.VertxRedisScenario;
import io.opentelemetry.conformance.scenario.sdk.ScenarioSdk;
import io.vertx.core.Vertx;
import io.vertx.core.tracing.TracingPolicy;
import io.vertx.tracing.opentelemetry.OpenTelemetryTracingFactory;

public final class VertxRedisNativeScenario {
  private VertxRedisNativeScenario() {}

  public static void main(String[] args) throws Exception {
    try (ScenarioSdk sdk = ScenarioSdk.initialize()) {
      VertxRedisScenario.run(
          Vertx.builder().withTracer(new OpenTelemetryTracingFactory(sdk.openTelemetry())),
          // The default PROPAGATE policy skips the client span when there's no parent trace.
          VertxRedisScenario.options().setTracingPolicy(TracingPolicy.ALWAYS),
          args[0]);
    }
  }
}
