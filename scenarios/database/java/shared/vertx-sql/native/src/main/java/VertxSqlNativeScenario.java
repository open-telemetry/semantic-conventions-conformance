/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
import io.opentelemetry.conformance.database.vertx.VertxSqlScenario;
import io.opentelemetry.conformance.scenario.sdk.ScenarioSdk;
import io.vertx.core.Vertx;
import io.vertx.core.tracing.TracingPolicy;
import io.vertx.tracing.opentelemetry.OpenTelemetryTracingFactory;

public final class VertxSqlNativeScenario {
  private VertxSqlNativeScenario() {}

  public static void main(String[] args) throws Exception {
    try (ScenarioSdk sdk = ScenarioSdk.initialize()) {
      VertxSqlScenario.run(
          Vertx.builder().withTracer(new OpenTelemetryTracingFactory(sdk.openTelemetry())),
          // The default PROPAGATE policy skips the client span when there's no parent trace.
          VertxSqlScenario.options().setTracingPolicy(TracingPolicy.ALWAYS));
    }
  }
}
