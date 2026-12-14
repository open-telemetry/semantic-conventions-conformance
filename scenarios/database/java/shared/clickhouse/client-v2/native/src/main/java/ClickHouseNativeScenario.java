/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
import com.clickhouse.client.api.observability.otel.OpenTelemetrySpanRecorder;
import io.opentelemetry.conformance.database.clickhouse.ClickHouseScenario;
import io.opentelemetry.conformance.scenario.sdk.ScenarioSdk;

public final class ClickHouseNativeScenario {
  private ClickHouseNativeScenario() {}

  public static void main(String[] args) {
    try (ScenarioSdk sdk = ScenarioSdk.initialize()) {
      ClickHouseScenario.run(
          builder -> builder.setSpanRecorder(new OpenTelemetrySpanRecorder(sdk.openTelemetry())));
    }
  }
}
