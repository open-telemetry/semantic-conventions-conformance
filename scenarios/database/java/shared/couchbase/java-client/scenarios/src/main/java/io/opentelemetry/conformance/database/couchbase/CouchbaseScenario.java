/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
package io.opentelemetry.conformance.database.couchbase;

import com.couchbase.client.java.Bucket;
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import io.opentelemetry.conformance.scenario.ScenarioEnvironment;
import java.time.Duration;

public final class CouchbaseScenario {
  private CouchbaseScenario() {}

  public static void main(String[] args) {
    run();
  }

  public static void run() {
    Cluster cluster =
        Cluster.connect(
            "couchbase://"
                + ScenarioEnvironment.require("DATABASE_HOST")
                + ":"
                + ScenarioEnvironment.require("DATABASE_PORT"),
            ScenarioEnvironment.require("DATABASE_USER"),
            ScenarioEnvironment.require("DATABASE_PASSWORD"));
    try {
      Bucket bucket = cluster.bucket(ScenarioEnvironment.require("DATABASE_NAME"));
      bucket.waitUntilReady(Duration.ofSeconds(30));
      Collection collection = bucket.defaultCollection();
      collection.upsert("conformance:kv", JsonObject.create().put("value", "expected"));
      JsonObject result = collection.get("conformance:kv").contentAsObject();
      if (!"expected".equals(result.getString("value"))) {
        throw new IllegalStateException("unexpected Couchbase document: " + result);
      }
    } finally {
      cluster.disconnect();
    }
  }
}
