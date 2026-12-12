/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
import io.opentelemetry.conformance.http.apachehttpclient.ApacheHttpClientAsyncClientScenario;

public final class ApacheHttpClientJavaagentAsyncClientScenario {
  private ApacheHttpClientJavaagentAsyncClientScenario() {}

  public static void main(String[] args) throws Exception {
    ApacheHttpClientAsyncClientScenario.run();
  }
}
