/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
package io.opentelemetry.conformance.database.vertx;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.opentelemetry.conformance.database.sql.SqlContract.Parameter;
import io.opentelemetry.conformance.database.sql.SqlContract.PreparedQuery;
import io.opentelemetry.conformance.database.sql.SqlContract.Query;
import io.vertx.core.Future;
import io.vertx.core.Promise;
import io.vertx.sqlclient.Row;
import io.vertx.sqlclient.RowIterator;
import io.vertx.sqlclient.RowSet;
import io.vertx.sqlclient.SqlClient;
import io.vertx.sqlclient.Tuple;
import java.lang.reflect.Proxy;
import java.util.List;
import java.util.concurrent.CompletionException;
import org.junit.jupiter.api.Test;

class VertxSqlScenarioTest {
  @Test
  void waitsForAndValidatesDirectResult() {
    Promise<RowSet<Row>> pending = Promise.promise();
    io.vertx.sqlclient.Query<?> query =
        proxy(io.vertx.sqlclient.Query.class, (method, args) -> pending.future());
    SqlClient client =
        proxy(
            SqlClient.class,
            (method, args) -> {
              assertEquals("SELECT direct", args[0]);
              return query;
            });

    Future<Void> result = VertxSqlScenario.run(client, new Query("SELECT direct"));
    assertFalse(result.isComplete());
    pending.complete(rows(true));
    assertTrue(result.succeeded());

    Promise<RowSet<Row>> invalid = Promise.promise();
    io.vertx.sqlclient.Query<?> invalidQuery =
        proxy(io.vertx.sqlclient.Query.class, (method, args) -> invalid.future());
    Future<Void> failed =
        VertxSqlScenario.run(
            proxy(SqlClient.class, (method, args) -> invalidQuery), new Query("SELECT direct"));
    invalid.complete(rows(false));
    assertThrows(
        CompletionException.class, () -> failed.toCompletionStage().toCompletableFuture().join());
  }

  @Test
  void rendersAndBindsPreparedQueryAndRejectsUnexpectedRows() {
    io.vertx.sqlclient.PreparedQuery<?> query =
        proxy(
            io.vertx.sqlclient.PreparedQuery.class,
            (method, args) -> {
              Tuple tuple = (Tuple) args[0];
              assertEquals(7, tuple.getInteger(0));
              assertEquals(-2, tuple.getInteger(1));
              return Future.succeededFuture(rows(7));
            });
    SqlClient client =
        proxy(
            SqlClient.class,
            (method, args) -> {
              assertEquals("SELECT $1, $2", args[0]);
              return query;
            });
    PreparedQuery operation =
        new PreparedQuery("SELECT ${1}, ${2}", List.of(new Parameter(7), new Parameter(-2)));
    assertTrue(VertxSqlScenario.run(client, operation).succeeded());

    io.vertx.sqlclient.PreparedQuery<?> invalid =
        proxy(
            io.vertx.sqlclient.PreparedQuery.class,
            (method, args) -> Future.succeededFuture(rows()));
    Future<Void> failed =
        VertxSqlScenario.run(proxy(SqlClient.class, (method, args) -> invalid), operation);
    assertThrows(
        CompletionException.class, () -> failed.toCompletionStage().toCompletableFuture().join());
  }

  @SuppressWarnings("unchecked")
  private static RowSet<Row> rows(Object... values) {
    var iterator = List.of(values).iterator();
    RowIterator<Row> rowIterator =
        proxy(
            RowIterator.class,
            (method, args) ->
                switch (method) {
                  case "hasNext" -> iterator.hasNext();
                  case "next" -> {
                    Object value = iterator.next();
                    yield proxy(Row.class, (rowMethod, rowArgs) -> value);
                  }
                  default -> throw new AssertionError(method);
                });
    return proxy(RowSet.class, (method, args) -> rowIterator);
  }

  @SuppressWarnings("unchecked")
  private static <T> T proxy(Class<T> type, Invocation invocation) {
    return (T)
        Proxy.newProxyInstance(
            type.getClassLoader(),
            new Class<?>[] {type},
            (proxy, method, args) -> invocation.invoke(method.getName(), args));
  }

  private interface Invocation {
    Object invoke(String method, Object[] args);
  }
}
