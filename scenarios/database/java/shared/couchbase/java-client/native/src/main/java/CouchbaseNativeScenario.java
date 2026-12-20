/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
import com.couchbase.client.tracing.opentelemetry.OpenTelemetryRequestTracer;
import io.opentelemetry.conformance.database.couchbase.CouchbaseScenario;
import io.opentelemetry.conformance.scenario.sdk.ScenarioSdk;

public final class CouchbaseNativeScenario {
  private CouchbaseNativeScenario() {}

  public static void main(String[] args) {
    try (ScenarioSdk sdk = ScenarioSdk.initialize()) {
      CouchbaseScenario.run(
          CouchbaseScenario.options()
              .environment(environment ->
                  environment.requestTracer(OpenTelemetryRequestTracer.wrap(sdk.openTelemetry()))));
    }
  }
}
