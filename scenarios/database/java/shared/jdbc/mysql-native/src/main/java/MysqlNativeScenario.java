/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
import io.opentelemetry.conformance.database.jdbc.JdbcScenario;
import io.opentelemetry.conformance.scenario.sdk.ScenarioSdk;

public final class MysqlNativeScenario {
  private MysqlNativeScenario() {}

  public static void main(String[] args) throws Exception {
    try (ScenarioSdk sdk = ScenarioSdk.initialize()) {
      JdbcScenario.run();
    }
  }
}
