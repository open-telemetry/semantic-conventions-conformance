/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
package io.opentelemetry.conformance.http.akkahttp;

import akka.actor.ActorSystem;
import akka.http.javadsl.Http;
import akka.http.javadsl.model.ContentTypes;
import akka.http.javadsl.model.HttpMethods;
import akka.http.javadsl.model.HttpRequest;
import akka.http.javadsl.model.headers.UserAgent;
import akka.http.javadsl.unmarshalling.Unmarshaller;
import io.opentelemetry.conformance.http.HttpClientWorkload;
import io.opentelemetry.conformance.http.HttpContract;
import io.opentelemetry.conformance.scenario.ScenarioEnvironment;
import java.util.concurrent.TimeUnit;

/** Runs the shared request contract through the Akka HTTP client. */
public final class AkkaHttpClientScenario {
  private AkkaHttpClientScenario() {}

  public static void main(String[] args) throws Exception {
    String baseUrl = ScenarioEnvironment.require("MOCK_SERVER_URL");
    ActorSystem system = ActorSystem.create("http-conformance");
    try {
      Http client = Http.get(system);
      HttpClientWorkload.drive(
          baseUrl,
          (method, url, body) -> {
            HttpRequest request =
                HttpRequest.create(url)
                    .withMethod(HttpMethods.lookup(method).orElseThrow())
                    .addHeader(UserAgent.create(HttpContract.USER_AGENT));
            if (body != null) {
              request = request.withEntity(ContentTypes.APPLICATION_JSON, body);
            }
            return client
                .singleRequest(request)
                .thenCompose(response ->
                    Unmarshaller.entityToString()
                        .unmarshal(response.entity(), system)
                        .thenApply(content ->
                            new HttpContract.Response(response.status().intValue(), content)))
                .toCompletableFuture()
                .get(HttpClientWorkload.REQUEST_TIMEOUT.toMillis(), TimeUnit.MILLISECONDS);
          });
    } finally {
      system.terminate();
      system
          .getWhenTerminated()
          .toCompletableFuture()
          .get(HttpClientWorkload.REQUEST_TIMEOUT.toMillis(), TimeUnit.MILLISECONDS);
    }
  }
}
