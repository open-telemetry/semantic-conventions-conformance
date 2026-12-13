/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
import com.clickhouse.client.api.Client;
import com.clickhouse.client.api.enums.Protocol;
import io.opentelemetry.conformance.database.clickhouse.ClickHouseScenario;
import io.opentelemetry.conformance.scenario.ScenarioEnvironment;

public final class ClickHouseJavaagentScenario {
  private ClickHouseJavaagentScenario() {}

  public static void main(String[] args) {
    try (Client client =
        new Client.Builder()
            .addEndpoint(
                Protocol.HTTP,
                ScenarioEnvironment.require("DATABASE_HOST"),
                Integer.parseInt(ScenarioEnvironment.require("DATABASE_PORT")),
                false)
            .setUsername(ScenarioEnvironment.require("DATABASE_USER"))
            .setPassword(ScenarioEnvironment.require("DATABASE_PASSWORD"))
            .setOption("database", ScenarioEnvironment.require("DATABASE_NAME"))
            .build()) {
      ClickHouseScenario.run(client);
    }
  }
}
