/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
package io.opentelemetry.conformance.rpc.thrift;

import java.util.function.UnaryOperator;

/** Runs the measured side in this JVM and the uninstrumented peer in another JVM. */
public final class ThriftScenario {
  private ThriftScenario() {}

  public static void main(String[] args) throws Exception {
    switch (args[0]) {
      case "client" -> ThriftWorkload.client(client -> client);
      case "server" -> ThriftWorkload.server(UnaryOperator.identity());
      case "peer-server" -> ThriftWorkload.peerServer();
      case "peer-client" -> ThriftWorkload.peerClient(Integer.parseInt(args[1]));
      default -> throw new IllegalArgumentException("unknown side: " + args[0]);
    }
  }
}
