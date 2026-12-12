/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
import io.opentelemetry.conformance.http.googlehttpclient.GoogleHttpClientClientScenario;

public final class GoogleHttpClientJavaagentClientScenario {
  private GoogleHttpClientJavaagentClientScenario() {}

  public static void main(String[] args) throws Exception {
    GoogleHttpClientClientScenario.run();
  }
}
