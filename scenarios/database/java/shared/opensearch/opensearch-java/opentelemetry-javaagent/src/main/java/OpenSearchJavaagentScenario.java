/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
import io.opentelemetry.conformance.database.opensearch.OpenSearchScenario;
import java.io.IOException;

public final class OpenSearchJavaagentScenario {
  private OpenSearchJavaagentScenario() {}

  public static void main(String[] args) throws IOException {
    OpenSearchScenario.run();
  }
}
