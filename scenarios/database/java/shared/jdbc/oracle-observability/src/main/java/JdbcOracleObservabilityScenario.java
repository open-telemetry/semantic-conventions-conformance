/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
import io.opentelemetry.conformance.database.jdbc.JdbcScenario;
import io.opentelemetry.conformance.scenario.sdk.ScenarioSdk;

public final class JdbcOracleObservabilityScenario {
  private JdbcOracleObservabilityScenario() {}

  public static void main(String[] args) throws Exception {
    System.setProperty("oracle.jdbc.provider.observability.enabledTracers", "OTEL");
    System.setProperty("oracle.jdbc.provider.observability.sensitiveDataEnabled", "true");
    try (ScenarioSdk sdk = ScenarioSdk.initialize()) {
      JdbcScenario.run();
    }
  }
}
