/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
import io.opentelemetry.conformance.database.mongodb.sync.MongoSyncScenario;

public final class MongoSyncJavaagentScenario {
  private MongoSyncJavaagentScenario() {}

  public static void main(String[] args) {
    MongoSyncScenario.run(args[0]);
  }
}
