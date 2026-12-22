/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
import io.opentelemetry.conformance.rpc.thrift.Echo;
import io.opentelemetry.conformance.rpc.thrift.ThriftWorkload;
import io.opentelemetry.conformance.rpc.thrift.ThriftWorkload.Operation;
import io.opentelemetry.conformance.scenario.sdk.ScenarioSdk;
import io.opentelemetry.instrumentation.thrift.v0_13.ThriftTelemetry;

public final class ThriftLibraryScenario {
  private ThriftLibraryScenario() {}

  public static void main(String[] args) throws Exception {
    try (ScenarioSdk sdk = ScenarioSdk.initialize()) {
      ThriftTelemetry telemetry = ThriftTelemetry.create(sdk.openTelemetry());
      switch (args[0]) {
        case "client" ->
            ThriftWorkload.client(client -> telemetry.wrapClient(client, Echo.Iface.class));
        case "server" ->
            ThriftWorkload.server(
                processor -> telemetry.wrapServerProcessor(processor, ""),
                Operation.valueOf(args[1]));
        default -> throw new IllegalArgumentException("unknown side: " + args[0]);
      }
    }
  }
}
