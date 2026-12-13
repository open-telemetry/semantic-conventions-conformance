/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
package io.opentelemetry.conformance.database.dynamodb;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Proxy;
import java.util.Map;
import org.junit.jupiter.api.Test;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.GetItemRequest;
import software.amazon.awssdk.services.dynamodb.model.GetItemResponse;
import software.amazon.awssdk.services.dynamodb.model.PutItemRequest;
import software.amazon.awssdk.services.dynamodb.model.PutItemResponse;
import software.amazon.awssdk.services.dynamodb.model.ReturnValue;

class DynamoDbScenarioTest {
  @Test
  void checksGetItemResponseAndRequest() {
    DynamoDbClient client = client("seed");
    DynamoDbScenario.run(client, "get");
    assertThrows(IllegalStateException.class, () -> DynamoDbScenario.run(client("wrong"), "get"));
  }

  @Test
  void checksPutItemPreviousValueAndRequest() {
    DynamoDbClient client = client("seed");
    DynamoDbScenario.run(client, "put");
    assertThrows(IllegalStateException.class, () -> DynamoDbScenario.run(client("wrong"), "put"));
  }

  private static DynamoDbClient client(String value) {
    return (DynamoDbClient)
        Proxy.newProxyInstance(
            DynamoDbClient.class.getClassLoader(),
            new Class<?>[] {DynamoDbClient.class},
            (proxy, method, args) -> {
              Map<String, AttributeValue> item =
                  Map.of("value", AttributeValue.builder().s(value).build());
              if (method.getName().equals("getItem") && args[0] instanceof GetItemRequest) {
                GetItemRequest request = (GetItemRequest) args[0];
                assertEquals("conformance", request.tableName());
                assertEquals("get", request.key().get("id").s());
                assertTrue(request.consistentRead());
                return GetItemResponse.builder().item(item).build();
              }
              if (method.getName().equals("putItem") && args[0] instanceof PutItemRequest) {
                PutItemRequest request = (PutItemRequest) args[0];
                assertEquals("conformance", request.tableName());
                assertEquals("put", request.item().get("id").s());
                assertEquals("updated", request.item().get("value").s());
                assertEquals(ReturnValue.ALL_OLD, request.returnValues());
                return PutItemResponse.builder().attributes(item).build();
              }
              if (method.isDefault()) {
                return InvocationHandler.invokeDefault(proxy, method, args);
              }
              throw new AssertionError(method);
            });
  }
}
