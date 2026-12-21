/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
import io.opentelemetry.conformance.database.redis.VertxRedisScenario;
import io.vertx.core.Vertx;

public final class VertxRedisJavaagentScenario {
  private VertxRedisJavaagentScenario() {}

  public static void main(String[] args) throws Exception {
    VertxRedisScenario.run(Vertx.builder(), VertxRedisScenario.options(), args[0]);
  }
}
