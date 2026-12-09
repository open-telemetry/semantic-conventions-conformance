/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
import io.opentelemetry.conformance.database.vertx.VertxSqlScenario;
import io.opentelemetry.conformance.scenario.ScenarioEnvironment;
import io.vertx.core.Vertx;
import io.vertx.sqlclient.Pool;
import io.vertx.sqlclient.PoolOptions;
import io.vertx.sqlclient.SqlConnectOptions;
import java.util.concurrent.TimeUnit;

public final class VertxSqlJavaagentScenario {
  private VertxSqlJavaagentScenario() {}

  public static void main(String[] args) throws Exception {
    if (args.length != 0) {
      throw new IllegalArgumentException("expected no Vert.x SQL operation arguments");
    }
    SqlConnectOptions options =
        SqlConnectOptions.fromUri(ScenarioEnvironment.require("VERTX_SQL_URL"))
            .setUser(ScenarioEnvironment.require("VERTX_SQL_USER"))
            .setPassword(ScenarioEnvironment.require("VERTX_SQL_PASSWORD"));
    Vertx vertx = Vertx.vertx();
    try {
      Pool pool = Pool.pool(vertx, options, new PoolOptions());
      try {
        VertxSqlScenario.run(pool)
            .toCompletionStage()
            .toCompletableFuture()
            .get(30, TimeUnit.SECONDS);
      } finally {
        pool.close().toCompletionStage().toCompletableFuture().get(30, TimeUnit.SECONDS);
      }
    } finally {
      vertx.close().toCompletionStage().toCompletableFuture().get(30, TimeUnit.SECONDS);
    }
  }
}
