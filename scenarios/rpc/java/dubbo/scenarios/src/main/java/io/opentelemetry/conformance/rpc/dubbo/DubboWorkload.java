/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
package io.opentelemetry.conformance.rpc.dubbo;

import org.apache.dubbo.config.ApplicationConfig;
import org.apache.dubbo.config.ProtocolConfig;
import org.apache.dubbo.config.ReferenceConfig;
import org.apache.dubbo.config.RegistryConfig;
import org.apache.dubbo.config.ServiceConfig;
import org.apache.dubbo.config.bootstrap.DubboBootstrap;

final class DubboWorkload {
  private static final String FAILURE_MESSAGE = "expected service failure";

  private DubboWorkload() {}

  static void call(String address) {
    ReferenceConfig<DubboEcho> reference = new ReferenceConfig<>();
    reference.setInterface(DubboEcho.class);
    reference.setUrl("dubbo://" + address);
    reference.setRetries(0);
    reference.setTimeout(10_000);

    DubboBootstrap bootstrap = bootstrap("dubbo-conformance-client");
    try {
      bootstrap.reference(reference).start();
      DubboEcho echo = reference.get();
      if (!"hello".equals(echo.success("hello"))) {
        throw new AssertionError("incorrect Dubbo echo response");
      }
      try {
        echo.failure();
        throw new AssertionError("expected Dubbo service failure");
      } catch (IllegalArgumentException e) {
        if (!FAILURE_MESSAGE.equals(e.getMessage())) {
          throw e;
        }
      }
    } finally {
      bootstrap.destroy();
    }
  }

  static void serve(ServerAction action) throws Exception {
    ServiceConfig<DubboEcho> service = new ServiceConfig<>();
    service.setInterface(DubboEcho.class);
    service.setRef(new EchoProvider());

    ProtocolConfig protocol = new ProtocolConfig("dubbo", -1);
    // Dubbo treats IPv4 loopback as a request to bind to all interfaces.
    protocol.setHost("::1");

    DubboBootstrap bootstrap = bootstrap("dubbo-conformance-server");
    try {
      bootstrap.protocol(protocol).service(service).start();
      action.run("[::1]:" + service.getExportedUrls().getFirst().getPort());
    } finally {
      bootstrap.destroy();
    }
  }

  private static DubboBootstrap bootstrap(String name) {
    ApplicationConfig application = new ApplicationConfig(name);
    application.setQosEnable(false);
    return DubboBootstrap.newInstance()
        .application(application)
        .registry(new RegistryConfig(RegistryConfig.NO_AVAILABLE));
  }

  @FunctionalInterface
  interface ServerAction {
    void run(String address) throws Exception;
  }

  public static final class EchoProvider implements DubboEcho {
    @Override
    public String success(String request) {
      return request;
    }

    @Override
    public String failure() {
      throw new IllegalArgumentException(FAILURE_MESSAGE);
    }
  }
}
