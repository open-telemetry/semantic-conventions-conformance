/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
import io.opentelemetry.conformance.rpc.dubbo.DubboScenario;
import io.opentelemetry.conformance.scenario.sdk.ScenarioSdk;

public final class DubboLibraryScenario {
  private DubboLibraryScenario() {}

  public static void main(String[] args) throws Exception {
    // The Dubbo instrumentation filters are discovered via SPI and use GlobalOpenTelemetry.
    try (ScenarioSdk sdk = ScenarioSdk.initialize()) {
      DubboScenario.main(args);
    }
  }
}
