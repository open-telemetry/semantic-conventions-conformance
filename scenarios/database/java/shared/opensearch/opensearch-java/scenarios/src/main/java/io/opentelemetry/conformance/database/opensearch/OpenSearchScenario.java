/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
package io.opentelemetry.conformance.database.opensearch;

import io.opentelemetry.conformance.scenario.ScenarioEnvironment;
import java.io.IOException;
import java.util.Set;
import java.util.stream.Collectors;
import org.apache.hc.core5.http.HttpHost;
import org.opensearch.client.json.JsonData;
import org.opensearch.client.opensearch.OpenSearchClient;
import org.opensearch.client.opensearch._types.FieldValue;
import org.opensearch.client.opensearch.core.SearchResponse;
import org.opensearch.client.transport.OpenSearchTransport;
import org.opensearch.client.transport.httpclient5.ApacheHttpClient5TransportBuilder;

public final class OpenSearchScenario {
  private OpenSearchScenario() {}

  public static void run() throws IOException {
    String host = ScenarioEnvironment.require("DATABASE_HOST");
    int port = Integer.parseInt(ScenarioEnvironment.require("DATABASE_PORT"));
    String index = ScenarioEnvironment.require("DATABASE_NAME");

    try (OpenSearchTransport transport =
        ApacheHttpClient5TransportBuilder.builder(new HttpHost("http", host, port)).build()) {
      OpenSearchClient client = new OpenSearchClient(transport);
      SearchResponse<JsonData> response =
          client.search(
              search ->
                  search
                      .index(index)
                      .query(query ->
                          query.term(term -> term.field("category").value(FieldValue.of("match")))),
              JsonData.class);
      Set<String> ids =
          response.hits().hits().stream().map(hit -> hit.id()).collect(Collectors.toSet());
      if (response.timedOut() || response.shards().failed() != 0 || !ids.equals(Set.of("1", "2"))) {
        throw new IllegalStateException("Unexpected OpenSearch search result: " + ids);
      }
    }
  }
}
