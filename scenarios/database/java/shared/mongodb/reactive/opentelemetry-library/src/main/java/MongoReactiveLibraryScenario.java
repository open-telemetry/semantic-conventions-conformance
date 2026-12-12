/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
import io.opentelemetry.conformance.database.mongodb.reactive.MongoReactiveScenario;
import io.opentelemetry.conformance.scenario.sdk.ScenarioSdk;
import io.opentelemetry.instrumentation.mongo.v3_1.MongoTelemetry;

public final class MongoReactiveLibraryScenario {
  private MongoReactiveLibraryScenario() {}

  public static void main(String[] args) throws Exception {
    try (ScenarioSdk sdk = ScenarioSdk.initialize()) {
      MongoReactiveScenario.run(
          args[0], MongoTelemetry.create(sdk.openTelemetry())::createCommandListener);
    }
  }
}
