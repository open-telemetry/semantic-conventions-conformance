/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
package io.opentelemetry.conformance.http.googlehttpclient;

import com.google.api.client.http.ByteArrayContent;
import com.google.api.client.http.GenericUrl;
import com.google.api.client.http.HttpRequest;
import com.google.api.client.http.HttpRequestFactory;
import com.google.api.client.http.HttpResponse;
import com.google.api.client.http.javanet.NetHttpTransport;
import io.opentelemetry.conformance.http.HttpClientWorkload;
import io.opentelemetry.conformance.http.HttpContract;
import io.opentelemetry.conformance.scenario.ScenarioEnvironment;
import java.nio.charset.StandardCharsets;

/** Runs the shared request contract through Google HTTP Client. */
public final class GoogleHttpClientClientScenario {
  private GoogleHttpClientClientScenario() {}

  public static void main(String[] args) throws Exception {
    HttpRequestFactory factory = new NetHttpTransport().createRequestFactory();
    HttpClientWorkload.drive(
        ScenarioEnvironment.require("MOCK_SERVER_URL"),
        (method, url, body) -> {
          HttpRequest request =
              factory.buildRequest(
                  method,
                  new GenericUrl(url),
                  body == null
                      ? null
                      : new ByteArrayContent(
                          HttpContract.CONTENT_TYPE, body.getBytes(StandardCharsets.UTF_8)));
          int timeoutMillis = Math.toIntExact(HttpClientWorkload.REQUEST_TIMEOUT.toMillis());
          request.setConnectTimeout(timeoutMillis);
          request.setReadTimeout(timeoutMillis);
          request.setThrowExceptionOnExecuteError(false);
          request.getHeaders().setUserAgent(HttpContract.USER_AGENT);
          HttpResponse response = request.execute();
          try {
            return new HttpContract.Response(response.getStatusCode(), response.parseAsString());
          } finally {
            response.disconnect();
          }
        });
  }
}
