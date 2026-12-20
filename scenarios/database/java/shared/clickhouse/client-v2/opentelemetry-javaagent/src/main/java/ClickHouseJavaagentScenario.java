/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
import io.opentelemetry.conformance.database.clickhouse.ClickHouseScenario;

public final class ClickHouseJavaagentScenario {
  private ClickHouseJavaagentScenario() {}

  public static void main(String[] args) {
    ClickHouseScenario.run(builder -> {});
  }
}
