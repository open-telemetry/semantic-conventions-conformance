/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
import io.opentelemetry.conformance.database.dynamodb.DynamoDbScenario;

public final class DynamoDbJavaagentScenario {
  private DynamoDbJavaagentScenario() {}

  public static void main(String[] args) {
    DynamoDbScenario.run(args[0]);
  }
}
