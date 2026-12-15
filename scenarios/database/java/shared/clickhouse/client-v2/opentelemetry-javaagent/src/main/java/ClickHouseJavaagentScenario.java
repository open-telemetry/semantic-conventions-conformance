/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
import com.clickhouse.client.api.Client;
import com.clickhouse.client.api.enums.Protocol;
import io.opentelemetry.conformance.database.sql.SqlContract;
import io.opentelemetry.conformance.database.sql.SqlContract.Query;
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
            .setDefaultDatabase(ScenarioEnvironment.require("DATABASE_NAME"))
            .build()) {
      Query query = (Query) SqlContract.selectedScenario();
      client.queryAll(query.sql());
    }
  }
}
