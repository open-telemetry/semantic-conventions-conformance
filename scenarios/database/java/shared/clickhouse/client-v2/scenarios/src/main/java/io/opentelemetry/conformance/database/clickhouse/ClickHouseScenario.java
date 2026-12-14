/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
package io.opentelemetry.conformance.database.clickhouse;

import com.clickhouse.client.api.Client;
import com.clickhouse.client.api.enums.Protocol;
import io.opentelemetry.conformance.database.sql.SqlContract;
import io.opentelemetry.conformance.database.sql.SqlContract.Query;
import io.opentelemetry.conformance.scenario.ScenarioEnvironment;
import java.util.function.Consumer;

public final class ClickHouseScenario {
  private ClickHouseScenario() {}

  public static void run(Consumer<Client.Builder> configureClient) {
    Client.Builder builder =
        new Client.Builder()
            .addEndpoint(
                Protocol.HTTP,
                ScenarioEnvironment.require("DATABASE_HOST"),
                Integer.parseInt(ScenarioEnvironment.require("DATABASE_PORT")),
                false)
            .setUsername(ScenarioEnvironment.require("DATABASE_USER"))
            .setPassword(ScenarioEnvironment.require("DATABASE_PASSWORD"))
            .setDefaultDatabase(ScenarioEnvironment.require("DATABASE_NAME"));
    configureClient.accept(builder);

    try (Client client = builder.build()) {
      Query query = (Query) SqlContract.selectedScenario();
      client.queryAll(query.sql());
    }
  }
}
