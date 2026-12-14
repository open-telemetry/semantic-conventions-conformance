/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
import com.clickhouse.client.api.Client;
import com.clickhouse.client.api.enums.Protocol;
import com.clickhouse.client.api.query.GenericRecord;
import io.opentelemetry.conformance.database.sql.SqlContract;
import io.opentelemetry.conformance.database.sql.SqlContract.Query;
import io.opentelemetry.conformance.scenario.ScenarioEnvironment;
import java.util.List;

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
      run(client, SqlContract.selectedScenario());
    }
  }

  private static void run(Client client, SqlContract.Operation operation) {
    if (!(operation instanceof Query query)) {
      throw new IllegalArgumentException("unsupported ClickHouse operation: " + operation);
    }

    List<GenericRecord> records = client.queryAll(query.sql());
    if (records.size() != 1 || records.get(0).getInteger("result") != 1) {
      throw new IllegalStateException("ClickHouse query returned an unexpected result");
    }
  }
}
