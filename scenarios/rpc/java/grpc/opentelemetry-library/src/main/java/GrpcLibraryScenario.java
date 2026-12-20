/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
import io.opentelemetry.conformance.rpc.GrpcScenario;
import io.opentelemetry.conformance.scenario.sdk.ScenarioSdk;
import io.opentelemetry.instrumentation.grpc.v1_6.GrpcTelemetry;

public final class GrpcLibraryScenario {
  private GrpcLibraryScenario() {}

  public static void main(String[] args) throws Exception {
    try (ScenarioSdk sdk = ScenarioSdk.initialize()) {
      GrpcTelemetry telemetry = GrpcTelemetry.create(sdk.openTelemetry());
      switch (args[0]) {
        case "client" ->
            GrpcScenario.client(builder -> builder.intercept(telemetry.createClientInterceptor()));
        case "server" ->
            GrpcScenario.server(builder -> builder.intercept(telemetry.createServerInterceptor()));
        default -> throw new IllegalArgumentException("unknown side: " + args[0]);
      }
    }
  }
}
