/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
package io.opentelemetry.conformance.http.pekkohttp;

import io.opentelemetry.conformance.http.HttpClientWorkload;
import io.opentelemetry.conformance.http.HttpContract;
import io.opentelemetry.conformance.scenario.ScenarioEnvironment;
import io.opentelemetry.conformance.scenario.ScenarioLifecycle;
import java.util.concurrent.TimeUnit;
import org.apache.pekko.actor.ActorSystem;
import org.apache.pekko.http.javadsl.Http;
import org.apache.pekko.http.javadsl.model.ContentTypes;
import org.apache.pekko.http.javadsl.model.HttpEntities;
import org.apache.pekko.http.javadsl.model.HttpMethods;
import org.apache.pekko.http.javadsl.model.HttpRequest;
import org.apache.pekko.http.javadsl.model.headers.UserAgent;

/** Runs the shared request contract through the Pekko HTTP client. */
public final class PekkoHttpClientScenario {
  private PekkoHttpClientScenario() {}

  public static void main(String[] args) throws Exception {
    String baseUrl = ScenarioEnvironment.require("MOCK_SERVER_URL");
    ActorSystem system = ActorSystem.create("http-conformance");
    try {
      Http client = Http.get(system);
      long timeoutMillis = HttpClientWorkload.REQUEST_TIMEOUT.toMillis();
      HttpClientWorkload.drive(
          baseUrl,
          (method, url, body) -> {
            HttpRequest request =
                HttpRequest.create(url)
                    .withMethod(HttpMethods.lookup(method).orElseThrow())
                    .addHeader(UserAgent.create(HttpContract.USER_AGENT));
            if (body != null) {
              request =
                  request.withEntity(HttpEntities.create(ContentTypes.APPLICATION_JSON, body));
            }

            return client
                .singleRequest(request)
                .thenCompose(response ->
                    response
                        .entity()
                        .toStrict(timeoutMillis, system)
                        .thenApply(entity ->
                            new HttpContract.Response(
                                response.status().intValue(), entity.getData().utf8String())))
                .toCompletableFuture()
                .get(timeoutMillis, TimeUnit.MILLISECONDS);
          });
    } finally {
      ScenarioLifecycle.exitAfterFlush();
      system.terminate();
      system.getWhenTerminated().toCompletableFuture().get(10, TimeUnit.SECONDS);
    }
  }
}
