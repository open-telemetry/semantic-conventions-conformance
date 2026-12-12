/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
import io.opentelemetry.conformance.http.jetty.JettyServerScenario;

public final class JettyJavaagentServerScenario {
  private JettyJavaagentServerScenario() {}

  public static void main(String[] args) throws Exception {
    JettyServerScenario.run();
  }
}
