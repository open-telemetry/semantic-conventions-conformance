/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
import io.opentelemetry.conformance.database.vertx.VertxSqlScenario;
import io.vertx.core.Vertx;

public final class VertxSqlJavaagentScenario {
  private VertxSqlJavaagentScenario() {}

  public static void main(String[] args) throws Exception {
    VertxSqlScenario.run(Vertx.builder(), VertxSqlScenario.options());
  }
}
