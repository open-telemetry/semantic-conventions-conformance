/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
import io.opentelemetry.conformance.database.couchbase.CouchbaseScenario;

public final class CouchbaseJavaagentScenario {
  private CouchbaseJavaagentScenario() {}

  public static void main(String[] args) {
    CouchbaseScenario.run(CouchbaseScenario.options());
  }
}
