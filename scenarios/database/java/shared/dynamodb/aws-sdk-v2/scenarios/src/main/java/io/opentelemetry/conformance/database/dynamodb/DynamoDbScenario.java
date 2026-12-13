/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
package io.opentelemetry.conformance.database.dynamodb;

import java.net.URI;
import java.util.Map;
import software.amazon.awssdk.auth.credentials.AwsBasicCredentials;
import software.amazon.awssdk.auth.credentials.StaticCredentialsProvider;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.BillingMode;
import software.amazon.awssdk.services.dynamodb.model.KeyType;
import software.amazon.awssdk.services.dynamodb.model.ReturnValue;
import software.amazon.awssdk.services.dynamodb.model.ScalarAttributeType;

public final class DynamoDbScenario {
  private static final String TABLE = "conformance";
  private static final Map<String, AttributeValue> KEY = Map.of("id", value("get"));

  private DynamoDbScenario() {}

  private static AttributeValue value(String value) {
    return AttributeValue.builder().s(value).build();
  }

  public static void run(String operation) {
    URI endpoint =
        URI.create(
            "http://" + System.getenv("DATABASE_HOST") + ":" + System.getenv("DATABASE_PORT"));
    try (DynamoDbClient client =
        DynamoDbClient.builder()
            .endpointOverride(endpoint)
            .region(Region.US_EAST_1)
            .credentialsProvider(
                StaticCredentialsProvider.create(AwsBasicCredentials.create("local", "local")))
            .build()) {
      run(client, operation);
    }
  }

  static void run(DynamoDbClient client, String operation) {
    switch (operation) {
      case "bootstrap":
        client.createTable(request ->
            request
                .tableName(TABLE)
                .attributeDefinitions(
                    a -> a.attributeName("id").attributeType(ScalarAttributeType.S))
                .keySchema(k -> k.attributeName("id").keyType(KeyType.HASH))
                .billingMode(BillingMode.PAY_PER_REQUEST));
        if (client
            .waiter()
            .waitUntilTableExists(request -> request.tableName(TABLE))
            .matched()
            .response()
            .isEmpty()) {
          throw new IllegalStateException("DynamoDB table did not become ready");
        }
        client.putItem(request ->
            request.tableName(TABLE).item(Map.of("id", value("get"), "value", value("seed"))));
        client.putItem(request ->
            request.tableName(TABLE).item(Map.of("id", value("put"), "value", value("seed"))));
        break;
      case "put":
        Map<String, AttributeValue> previous =
            client
                .putItem(request ->
                    request
                        .tableName(TABLE)
                        .item(Map.of("id", value("put"), "value", value("updated")))
                        .returnValues(ReturnValue.ALL_OLD))
                .attributes();
        if (!value("seed").equals(previous.get("value"))) {
          throw new IllegalStateException("PutItem returned unexpected previous item: " + previous);
        }
        break;
      case "get":
        Map<String, AttributeValue> item =
            client
                .getItem(request -> request.tableName(TABLE).key(KEY).consistentRead(true))
                .item();
        if (!value("seed").equals(item.get("value"))) {
          throw new IllegalStateException("GetItem returned unexpected item: " + item);
        }
        break;
      default:
        throw new IllegalArgumentException("unknown DynamoDB operation: " + operation);
    }
  }
}
