/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
package io.opentelemetry.conformance.rpc.dubbo;

import io.opentelemetry.conformance.scenario.ScenarioLifecycle;
import java.io.IOException;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.FutureTask;
import java.util.concurrent.TimeUnit;

/** Runs the measured side in this JVM and the peer in a separate JVM without a telemetry SDK. */
public final class DubboScenario {
  private DubboScenario() {}

  public static void main(String[] args) throws Exception {
    switch (args[0]) {
      case "client" -> client();
      case "server" -> DubboWorkload.serve(address -> finish(peer("peer-client", address)));
      case "peer-client" -> DubboWorkload.call(args[1]);
      case "peer-server" -> peerServer();
      default -> throw new IllegalArgumentException("unknown side: " + args[0]);
    }
  }

  private static void client() throws Exception {
    Process peer = peer("peer-server");
    try {
      FutureTask<String> ready =
          new FutureTask<>(peer.inputReader(StandardCharsets.UTF_8)::readLine);
      Thread.startVirtualThread(ready);
      String address = ready.get(30, TimeUnit.SECONDS);
      if (address == null) {
        finish(peer);
        throw new IllegalStateException("Dubbo peer did not publish its address");
      }
      DubboWorkload.call(address);
      peer.getOutputStream().close();
      finish(peer);
    } finally {
      if (peer.isAlive()) {
        peer.destroyForcibly();
      }
    }
  }

  private static void peerServer() throws Exception {
    // Dubbo may log to stdout, so reserve the original stream for the ready address.
    PrintStream ready = System.out;
    System.setOut(System.err);
    DubboWorkload.serve(address -> {
      ready.println(address);
      ready.flush();
      ScenarioLifecycle.waitForEof();
    });
  }

  private static Process peer(String... args) throws IOException {
    List<String> command = new ArrayList<>();
    command.add(Path.of(System.getProperty("java.home"), "bin", "java").toString());
    command.add("-cp");
    command.add(System.getProperty("java.class.path"));
    command.add(DubboScenario.class.getName());
    command.addAll(List.of(args));
    ProcessBuilder builder =
        new ProcessBuilder(command).redirectError(ProcessBuilder.Redirect.INHERIT);
    if (args[0].equals("peer-client")) {
      builder.redirectOutput(ProcessBuilder.Redirect.INHERIT);
    }
    return builder.start();
  }

  private static void finish(Process peer) throws InterruptedException {
    try {
      if (!peer.waitFor(30, TimeUnit.SECONDS)) {
        throw new IllegalStateException("Dubbo peer timed out");
      }
      if (peer.exitValue() != 0) {
        throw new IllegalStateException("Dubbo peer failed: " + peer.exitValue());
      }
    } finally {
      if (peer.isAlive()) {
        peer.destroyForcibly();
      }
    }
  }
}
