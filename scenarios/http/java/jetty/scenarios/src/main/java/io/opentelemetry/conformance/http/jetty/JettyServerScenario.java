/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
package io.opentelemetry.conformance.http.jetty;

import io.opentelemetry.conformance.http.HttpContract;
import io.opentelemetry.conformance.http.HttpContract.Response;
import io.opentelemetry.conformance.http.HttpServerWorkload;
import io.opentelemetry.conformance.scenario.ScenarioLifecycle;
import java.nio.charset.StandardCharsets;
import org.eclipse.jetty.http.HttpHeader;
import org.eclipse.jetty.http.pathmap.UriTemplatePathSpec;
import org.eclipse.jetty.io.Content;
import org.eclipse.jetty.server.Handler;
import org.eclipse.jetty.server.Request;
import org.eclipse.jetty.server.Server;
import org.eclipse.jetty.server.ServerConnector;
import org.eclipse.jetty.server.handler.PathMappingsHandler;
import org.eclipse.jetty.util.Callback;

/** Hosts the shared HTTP exchanges on Jetty's native path mappings until the driver says stop. */
public final class JettyServerScenario {
  private JettyServerScenario() {}

  public static void main(String[] args) throws Exception {
    run();
  }

  public static void run() throws Exception {
    Server server = new Server();
    server.setStopTimeout(5000);
    ServerConnector connector = new ServerConnector(server);
    connector.setHost("127.0.0.1");
    connector.setPort(HttpServerWorkload.scenarioPort());
    server.addConnector(connector);

    PathMappingsHandler routes = new PathMappingsHandler();
    Handler handler = new ConformanceHandler();
    routes.addMapping(new UriTemplatePathSpec("/health"), handler);
    routes.addMapping(new UriTemplatePathSpec("/users/{userId}"), handler);
    routes.addMapping(new UriTemplatePathSpec("/items"), handler);
    routes.addMapping(new UriTemplatePathSpec("/status/{code}"), handler);
    server.setHandler(routes);

    server.start();
    try {
      ScenarioLifecycle.waitForEof();
    } finally {
      server.stop();
    }
  }

  private static final class ConformanceHandler extends Handler.Abstract {
    @Override
    public boolean handle(
        Request request, org.eclipse.jetty.server.Response response, Callback callback)
        throws Exception {
      byte[] requestBody = Request.asInputStream(request).readAllBytes();
      Response answer =
          HttpServerWorkload.respond(
              request.getMethod(),
              request.getHttpURI().getCanonicalPath(),
              requestBody.length == 0 ? null : new String(requestBody, StandardCharsets.UTF_8));

      response.setStatus(answer.statusCode());
      response.getHeaders().put(HttpHeader.CONTENT_TYPE, HttpContract.CONTENT_TYPE);
      Content.Sink.write(response, true, answer.body(), callback);
      return true;
    }
  }
}
