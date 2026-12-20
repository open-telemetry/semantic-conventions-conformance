/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
package io.opentelemetry.conformance.database.vertx;

import io.opentelemetry.conformance.database.sql.SqlContract;
import io.opentelemetry.conformance.database.sql.SqlContract.Operation;
import io.opentelemetry.conformance.database.sql.SqlContract.PreparedQuery;
import io.opentelemetry.conformance.database.sql.SqlContract.Query;
import io.opentelemetry.conformance.scenario.ScenarioEnvironment;
import io.vertx.core.Future;
import io.vertx.core.Vertx;
import io.vertx.core.VertxBuilder;
import io.vertx.sqlclient.Pool;
import io.vertx.sqlclient.PoolOptions;
import io.vertx.sqlclient.Row;
import io.vertx.sqlclient.RowSet;
import io.vertx.sqlclient.SqlClient;
import io.vertx.sqlclient.SqlConnectOptions;
import io.vertx.sqlclient.Tuple;
import java.util.concurrent.TimeUnit;

/** Exercises direct and prepared Vert.x SQL queries. */
public final class VertxSqlScenario {
  private VertxSqlScenario() {}

  public static SqlConnectOptions options() {
    return SqlConnectOptions.fromUri(ScenarioEnvironment.require("VERTX_SQL_URL"))
        .setUser(ScenarioEnvironment.require("VERTX_SQL_USER"))
        .setPassword(ScenarioEnvironment.require("VERTX_SQL_PASSWORD"));
  }

  public static void run(VertxBuilder builder, SqlConnectOptions options) throws Exception {
    Vertx vertx = builder.build();
    try {
      Pool pool = Pool.pool(vertx, options, new PoolOptions());
      try {
        await(run(pool, SqlContract.selectedScenario()));
      } finally {
        await(pool.close());
      }
    } finally {
      await(vertx.close());
    }
  }

  private static void await(Future<Void> future) throws Exception {
    future.toCompletionStage().toCompletableFuture().get(30, TimeUnit.SECONDS);
  }

  static Future<Void> run(SqlClient client, Operation operation) {
    if (operation instanceof Query query) {
      return client.query(query.sql()).execute().map(VertxSqlScenario::checkDirectResult);
    }
    if (operation instanceof PreparedQuery query) {
      Tuple values = Tuple.tuple();
      query.parameters().forEach(parameter -> values.addInteger(parameter.integer()));
      return client
          .preparedQuery(query.renderSql(index -> "$" + index))
          .execute(values)
          .map(rows -> checkPreparedResult(rows, query.parameters().get(0).integer()));
    }
    throw new IllegalArgumentException("unsupported Vert.x SQL operation: " + operation);
  }

  private static Void checkDirectResult(RowSet<Row> rows) {
    var iterator = rows.iterator();
    if (!iterator.hasNext()
        || !Boolean.TRUE.equals(iterator.next().getBoolean(0))
        || iterator.hasNext()) {
      throw new IllegalStateException("direct query returned an unexpected result");
    }
    return null;
  }

  private static Void checkPreparedResult(RowSet<Row> rows, int expected) {
    var iterator = rows.iterator();
    if (!iterator.hasNext()
        || !Integer.valueOf(expected).equals(iterator.next().getInteger(0))
        || iterator.hasNext()) {
      throw new IllegalStateException("prepared query returned an unexpected result");
    }
    return null;
  }
}
