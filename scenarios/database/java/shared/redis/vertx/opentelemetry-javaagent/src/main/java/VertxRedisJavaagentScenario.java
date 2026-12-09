/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
import io.opentelemetry.conformance.scenario.ScenarioEnvironment;
import io.vertx.core.Future;
import io.vertx.core.Vertx;
import io.vertx.redis.client.Command;
import io.vertx.redis.client.Redis;
import io.vertx.redis.client.RedisConnection;
import io.vertx.redis.client.RedisOptions;
import io.vertx.redis.client.Request;
import io.vertx.redis.client.Response;
import java.net.URI;
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;

public final class VertxRedisJavaagentScenario {
  private VertxRedisJavaagentScenario() {}

  public static void main(String[] args) throws Exception {
    if (args.length != 1) {
      throw new IllegalArgumentException("expected one Vert.x Redis operation argument");
    }
    int database = Integer.parseInt(ScenarioEnvironment.require("DATABASE_NAME"));
    if (database < 0) {
      throw new IllegalArgumentException(
          "DATABASE_NAME must be a non-negative Redis database index");
    }
    String host = ScenarioEnvironment.require("DATABASE_HOST");
    int port = Integer.parseInt(ScenarioEnvironment.require("DATABASE_PORT"));
    String user = ScenarioEnvironment.require("DATABASE_USER");
    String password = ScenarioEnvironment.requirePresent("DATABASE_PASSWORD");
    RedisOptions options =
        new RedisOptions()
            .setConnectionString(
                new URI("redis", null, host, port, "/" + database, null, null).toString());
    if (!password.isEmpty()) {
      options.setUser(user).setPassword(password);
    }
    Vertx vertx = Vertx.vertx();
    try {
      Redis client = Redis.createClient(vertx, options);
      try {
        RedisConnection connection = await(client.connect());
        try {
          switch (args[0]) {
            case "set_get":
              requireValue(
                  await(connection.send(request(Command.SET, "conformance:value", "value"))), "OK");
              requireValue(
                  await(connection.send(request(Command.GET, "conformance:value"))), "value");
              break;
            case "pipeline":
              pipeline(connection);
              break;
            case "error":
              error(connection);
              break;
            default:
              throw new IllegalArgumentException("unknown Vert.x Redis operation: " + args[0]);
          }
        } finally {
          await(connection.close());
        }
      } finally {
        await(client.close());
      }
    } finally {
      await(vertx.close());
    }
  }

  private static void pipeline(RedisConnection connection) throws Exception {
    List<Response> responses =
        await(
            connection.batch(
                List.of(
                    request(Command.SET, "conformance:pipeline:1", "first"),
                    request(Command.SET, "conformance:pipeline:2", "second"))));
    if (responses.size() != 2) {
      throw new IllegalStateException("expected two pipeline responses, got " + responses.size());
    }
    requireValue(responses.get(0), "OK");
    requireValue(responses.get(1), "OK");
    requireValue(await(connection.send(request(Command.GET, "conformance:pipeline:1"))), "first");
    requireValue(await(connection.send(request(Command.GET, "conformance:pipeline:2"))), "second");
  }

  private static void error(RedisConnection connection) throws Exception {
    String key = "conformance:error";
    requireValue(await(connection.send(request(Command.SET, key, "not-a-list"))), "OK");
    try {
      await(connection.send(request(Command.LPUSH, key, "value")));
      throw new IllegalStateException("LPUSH unexpectedly accepted a string key");
    } catch (ExecutionException expected) {
      if (expected.getCause() == null
          || expected.getCause().getMessage() == null
          || !expected.getCause().getMessage().contains("WRONGTYPE")) {
        throw expected;
      }
    }
  }

  private static Request request(Command command, String... arguments) {
    Request request = Request.cmd(command);
    for (String argument : arguments) {
      request.arg(argument);
    }
    return request;
  }

  private static <T> T await(Future<T> future) throws Exception {
    return future.toCompletionStage().toCompletableFuture().get(10, TimeUnit.SECONDS);
  }

  private static void requireValue(Response actual, String expected) {
    if (actual == null || !expected.equals(actual.toString())) {
      throw new IllegalStateException("expected " + expected + ", got " + actual);
    }
  }
}
