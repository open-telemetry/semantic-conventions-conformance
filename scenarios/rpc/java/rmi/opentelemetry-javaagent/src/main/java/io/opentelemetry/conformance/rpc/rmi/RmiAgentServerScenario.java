/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
package io.opentelemetry.conformance.rpc.rmi;

public final class RmiAgentServerScenario {
  private RmiAgentServerScenario() {}

  public static void main(String[] args) throws Exception {
    var client =
        new ProcessBuilder(
            "otel-conformance-java",
            "run",
            "rmi:opentelemetry-javaagent",
            RmiScenario.class.getName(),
            "peer-client",
            args[0]);
    // The server advice needs context injected by the client agent.
    client.environment().put("OTEL_TRACES_EXPORTER", "none");
    client.environment().put("OTEL_METRICS_EXPORTER", "none");
    client.environment().put("OTEL_LOGS_EXPORTER", "none");
    RmiScenario.server(client);
  }
}
