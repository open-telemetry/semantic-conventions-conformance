/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
import io.opentelemetry.conformance.rpc.sofarpc.SofaRpcScenario;
import io.opentelemetry.conformance.scenario.sdk.ScenarioSdk;

public final class SofaRpcLibraryScenario {
  private SofaRpcLibraryScenario() {}

  public static void main(String[] args) throws Exception {
    // SOFARPC loads the instrumentation filters via SPI; they use GlobalOpenTelemetry.
    try (ScenarioSdk sdk = ScenarioSdk.initialize()) {
      SofaRpcScenario.main(args);
    }
  }
}
