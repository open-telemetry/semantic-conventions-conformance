/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
import io.opentelemetry.conformance.http.vertxhttpclient.VertxHttpClientClientScenario;
import io.opentelemetry.conformance.scenario.sdk.ScenarioSdk;
import io.vertx.core.Vertx;
import io.vertx.core.http.HttpClientOptions;
import io.vertx.core.tracing.TracingPolicy;
import io.vertx.tracing.opentelemetry.OpenTelemetryTracingFactory;

public final class VertxHttpClientNativeClientScenario {
  private VertxHttpClientNativeClientScenario() {}

  public static void main(String[] args) throws Exception {
    try (ScenarioSdk sdk = ScenarioSdk.initialize()) {
      Vertx vertx =
          Vertx.builder().withTracer(new OpenTelemetryTracingFactory(sdk.openTelemetry())).build();
      // The default PROPAGATE policy skips the client span when there's no parent trace.
      var options = new HttpClientOptions().setTracingPolicy(TracingPolicy.ALWAYS);
      VertxHttpClientClientScenario.run(vertx, vertx.createHttpClient(options));
    }
  }
}
