/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
import com.couchbase.client.java.ClusterOptions;
import com.couchbase.client.tracing.opentelemetry.OpenTelemetryRequestTracer;
import io.opentelemetry.conformance.database.couchbase.CouchbaseScenario;
import io.opentelemetry.conformance.scenario.ScenarioEnvironment;
import io.opentelemetry.conformance.scenario.sdk.ScenarioSdk;

public final class CouchbaseNativeScenario {
  private CouchbaseNativeScenario() {}

  public static void main(String[] args) {
    try (ScenarioSdk sdk = ScenarioSdk.initialize()) {
      CouchbaseScenario.run(
          ClusterOptions.clusterOptions(
                  ScenarioEnvironment.require("DATABASE_USER"),
                  ScenarioEnvironment.require("DATABASE_PASSWORD"))
              .environment(
                  environment ->
                      environment.requestTracer(
                          OpenTelemetryRequestTracer.wrap(sdk.openTelemetry()))));
    }
  }
}
