/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
package io.opentelemetry.conformance.http.vertxhttpclient;

import io.opentelemetry.conformance.http.HttpClientWorkload;
import io.opentelemetry.conformance.http.HttpContract;
import io.opentelemetry.conformance.scenario.ScenarioEnvironment;
import io.vertx.core.Vertx;
import io.vertx.core.http.HttpClient;
import io.vertx.core.http.HttpMethod;
import io.vertx.core.http.RequestOptions;
import java.util.concurrent.TimeUnit;

/** Runs the shared request contract through the Vert.x HTTP client. */
public final class VertxHttpClientClientScenario {
  private VertxHttpClientClientScenario() {}

  public static void main(String[] args) throws Exception {
    Vertx vertx = Vertx.vertx();
    run(vertx, vertx.createHttpClient());
  }

  public static void run(Vertx vertx, HttpClient client) throws Exception {
    try {
      HttpClientWorkload.drive(
          ScenarioEnvironment.require("MOCK_SERVER_URL"),
          (method, url, body) ->
              client
                  .request(
                      new RequestOptions()
                          .setAbsoluteURI(url)
                          .setMethod(HttpMethod.valueOf(method))
                          .putHeader("user-agent", HttpContract.USER_AGENT))
                  .compose(request -> {
                    if (body != null) {
                      request.putHeader("content-type", HttpContract.CONTENT_TYPE);
                    }
                    return (body == null ? request.send() : request.send(body))
                        .compose(response ->
                            response
                                .body()
                                .map(buffer ->
                                    checkResponse(response.statusCode(), buffer.toString())));
                  })
                  .toCompletionStage()
                  .toCompletableFuture()
                  .get(HttpClientWorkload.REQUEST_TIMEOUT.toMillis(), TimeUnit.MILLISECONDS));
    } finally {
      client.close();
      vertx
          .close()
          .toCompletionStage()
          .toCompletableFuture()
          .get(HttpClientWorkload.REQUEST_TIMEOUT.toMillis(), TimeUnit.MILLISECONDS);
    }
  }

  private static HttpContract.Response checkResponse(int status, String body) {
    var exchange = HttpContract.scenarioRequest();
    if (status != exchange.status() || !body.equals(exchange.renderResponseBody(exchange.body()))) {
      throw new IllegalStateException(
          "Unexpected response for " + exchange.path() + ": " + status + " " + body);
    }
    return new HttpContract.Response(status, body);
  }
}
