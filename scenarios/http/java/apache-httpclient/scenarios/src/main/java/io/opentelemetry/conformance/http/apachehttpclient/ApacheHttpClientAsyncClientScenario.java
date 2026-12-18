/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
package io.opentelemetry.conformance.http.apachehttpclient;

import io.opentelemetry.conformance.http.HttpClientWorkload;
import io.opentelemetry.conformance.http.HttpContract;
import io.opentelemetry.conformance.scenario.ScenarioEnvironment;
import java.net.URI;
import java.util.concurrent.TimeUnit;
import org.apache.hc.client5.http.async.methods.SimpleHttpResponse;
import org.apache.hc.client5.http.async.methods.SimpleRequestBuilder;
import org.apache.hc.client5.http.impl.async.CloseableHttpAsyncClient;
import org.apache.hc.client5.http.impl.async.HttpAsyncClients;
import org.apache.hc.core5.http.ContentType;

/** Runs the shared request contract through Apache HttpClient 5's async API. */
public final class ApacheHttpClientAsyncClientScenario {
  private ApacheHttpClientAsyncClientScenario() {}

  public static void main(String[] args) throws Exception {
    try (CloseableHttpAsyncClient client = HttpAsyncClients.createDefault()) {
      client.start();
      HttpClientWorkload.drive(
          ScenarioEnvironment.require("MOCK_SERVER_URL"),
          (method, url, body) -> {
            SimpleRequestBuilder request =
                SimpleRequestBuilder.create(method)
                    .setUri(URI.create(url))
                    .setHeader("user-agent", HttpContract.USER_AGENT);
            if (body != null) {
              request.setBody(body, ContentType.parse(HttpContract.CONTENT_TYPE));
            }
            SimpleHttpResponse response =
                client
                    .execute(request.build(), null)
                    .get(HttpClientWorkload.REQUEST_TIMEOUT.toMillis(), TimeUnit.MILLISECONDS);
            return new HttpContract.Response(
                response.getCode(), response.getBodyText() == null ? "" : response.getBodyText());
          });
    }
  }
}
