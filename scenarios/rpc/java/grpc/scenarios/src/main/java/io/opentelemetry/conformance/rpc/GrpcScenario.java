/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
package io.opentelemetry.conformance.rpc;

import io.grpc.ManagedChannelBuilder;
import io.grpc.Server;
import io.grpc.ServerBuilder;
import io.opentelemetry.conformance.scenario.ScenarioLifecycle;
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.function.UnaryOperator;

/** Runs the measured side in this JVM and the uninstrumented peer in another JVM. */
public final class GrpcScenario {
  private GrpcScenario() {}

  public static void main(String[] args) throws Exception {
    switch (args[0]) {
      case "client" -> client(UnaryOperator.identity());
      case "server" -> server(UnaryOperator.identity());
      case "peer-server" -> peerServer();
      case "peer-client" -> GrpcWorkload.call(Integer.parseInt(args[1]), UnaryOperator.identity());
      default -> throw new IllegalArgumentException("unknown side: " + args[0]);
    }
  }

  public static void client(UnaryOperator<ManagedChannelBuilder<?>> customize) throws Exception {
    Process peer = peer("peer-server");
    try {
      BufferedReader output =
          new BufferedReader(new InputStreamReader(peer.getInputStream(), StandardCharsets.UTF_8));
      int port = Integer.parseInt(output.readLine());
      GrpcWorkload.call(port, customize);
    } finally {
      peer.getOutputStream().close();
      finish(peer);
    }
  }

  public static void server(UnaryOperator<ServerBuilder<?>> customize) throws Exception {
    ExecutorService executor = Executors.newSingleThreadExecutor();
    try {
      Server server =
          GrpcWorkload.startServer(builder -> customize.apply(builder).executor(executor));
      try {
        Process peer = peer("peer-client", Integer.toString(server.getPort()));
        finish(peer);
      } finally {
        if (!server.shutdownNow().awaitTermination(10, TimeUnit.SECONDS)) {
          throw new IllegalStateException("gRPC server did not terminate");
        }
      }

      // Transport termination does not wait for queued call completion callbacks.
      executor.shutdown();
      if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
        throw new IllegalStateException("gRPC server callbacks did not finish");
      }
    } finally {
      if (!executor.isTerminated()) {
        executor.shutdownNow();
      }
    }
  }

  private static void peerServer() throws Exception {
    Server server = GrpcWorkload.startServer(UnaryOperator.identity());
    try {
      System.out.println(server.getPort());
      System.out.flush();
      ScenarioLifecycle.waitForEof();
    } finally {
      server.shutdownNow().awaitTermination(10, TimeUnit.SECONDS);
    }
  }

  private static Process peer(String... args) throws IOException {
    java.util.List<String> command = new java.util.ArrayList<>();
    command.add(Path.of(System.getProperty("java.home"), "bin", "java").toString());
    command.add("-cp");
    command.add(System.getProperty("java.class.path"));
    command.add(GrpcScenario.class.getName());
    command.addAll(java.util.List.of(args));
    return new ProcessBuilder(command).redirectError(ProcessBuilder.Redirect.INHERIT).start();
  }

  private static void finish(Process process) throws Exception {
    if (!process.waitFor(30, TimeUnit.SECONDS)) {
      process.destroyForcibly();
      throw new IllegalStateException("gRPC peer timed out");
    }
    if (process.exitValue() != 0) {
      throw new IllegalStateException("gRPC peer failed: " + process.exitValue());
    }
  }
}
