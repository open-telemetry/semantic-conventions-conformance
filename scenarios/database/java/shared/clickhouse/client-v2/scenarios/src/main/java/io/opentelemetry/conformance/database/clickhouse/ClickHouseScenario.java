/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
package io.opentelemetry.conformance.database.clickhouse;

import com.clickhouse.client.api.Client;
import com.clickhouse.client.api.query.GenericRecord;
import io.opentelemetry.conformance.database.sql.SqlContract;
import io.opentelemetry.conformance.database.sql.SqlContract.Query;
import java.util.List;

/** Exercises a direct ClickHouse query and verifies its result. */
public final class ClickHouseScenario {
  private ClickHouseScenario() {}

  public static void run(Client client) {
    run(client, SqlContract.selectedScenario());
  }

  static void run(Client client, SqlContract.Operation operation) {
    if (!(operation instanceof Query query)) {
      throw new IllegalArgumentException("unsupported ClickHouse operation: " + operation);
    }

    List<GenericRecord> records = client.queryAll(query.sql());
    if (records.size() != 1 || records.get(0).getInteger("result") != 1) {
      throw new IllegalStateException("ClickHouse query returned an unexpected result");
    }
  }
}
