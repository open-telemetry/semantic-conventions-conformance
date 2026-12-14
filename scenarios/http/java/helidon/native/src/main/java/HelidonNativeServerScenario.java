/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
import io.helidon.tracing.providers.opentelemetry.HelidonOpenTelemetry;
import io.helidon.webserver.observe.ObserveFeature;
import io.helidon.webserver.observe.tracing.TracingObserver;
import io.opentelemetry.conformance.http.helidon.HelidonServerScenario;
import io.opentelemetry.conformance.scenario.sdk.ScenarioSdk;
import java.util.Map;

public final class HelidonNativeServerScenario {
  private HelidonNativeServerScenario() {}

  public static void main(String[] args) throws Exception {
    try (ScenarioSdk sdk = ScenarioSdk.initialize()) {
      var otel = sdk.openTelemetry();
      var tracer = HelidonOpenTelemetry.create(otel, otel.getTracer("helidon"), Map.of());
      HelidonServerScenario.run(
          routing -> {},
          server -> server.addFeature(ObserveFeature.just(TracingObserver.create(tracer))));
    }
  }
}
