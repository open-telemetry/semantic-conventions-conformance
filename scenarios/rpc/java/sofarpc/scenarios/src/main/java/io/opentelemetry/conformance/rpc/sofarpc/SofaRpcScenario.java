/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
package io.opentelemetry.conformance.rpc.sofarpc;

import com.alipay.sofa.rpc.config.ConsumerConfig;
import com.alipay.sofa.rpc.config.ProviderConfig;
import com.alipay.sofa.rpc.config.ServerConfig;
import com.alipay.sofa.rpc.context.RpcRuntimeContext;
import io.opentelemetry.conformance.scenario.ScenarioLifecycle;
import java.io.IOException;
import java.io.PrintStream;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.FutureTask;
import java.util.concurrent.TimeUnit;

public final class SofaRpcScenario {
  private static final String HOST = "127.0.0.1";
  private static final String PROTOCOL = "bolt";
  private static final String FAILURE_MESSAGE = "expected service failure";
  private static final long PEER_TIMEOUT_SECONDS = 30;

  private SofaRpcScenario() {}

  public static void main(String[] args) throws Exception {
    try {
      switch (args[0]) {
        case "client" -> client();
        case "server" -> finish(peer("peer-client", serve()));
        case "peer-client" -> call(args[1]);
        case "peer-server" -> peerServer();
        default -> throw new IllegalArgumentException("unknown side: " + args[0]);
      }
    } finally {
      RpcRuntimeContext.destroy();
    }
  }

  private static void call(String address) {
    ConsumerConfig<SofaRpcEcho> consumer =
        new ConsumerConfig<SofaRpcEcho>()
            .setInterfaceId(SofaRpcEcho.class.getName())
            .setProtocol(PROTOCOL)
            .setDirectUrl(PROTOCOL + "://" + address)
            .setRegister(false)
            .setRetries(0)
            .setTimeout(10_000);

    SofaRpcEcho echo = consumer.refer();
    if (!"hello".equals(echo.success("hello"))) {
      throw new AssertionError("incorrect SOFARPC echo response");
    }
    try {
      echo.failure();
      throw new AssertionError("expected SOFARPC service failure");
    } catch (IllegalArgumentException e) {
      if (!FAILURE_MESSAGE.equals(e.getMessage())) {
        throw e;
      }
    }
  }

  private static String serve() throws IOException {
    // Bolt needs a concrete port in the server config to construct the direct URL.
    int port;
    try (ServerSocket socket = new ServerSocket(0, 1, InetAddress.getByName(HOST))) {
      port = socket.getLocalPort();
    }
    ServerConfig server = new ServerConfig().setProtocol(PROTOCOL).setHost(HOST).setPort(port);
    new ProviderConfig<SofaRpcEcho>()
        .setInterfaceId(SofaRpcEcho.class.getName())
        .setRef(new EchoProvider())
        .setServer(server)
        .setRegister(false)
        .export();
    return HOST + ":" + server.getPort();
  }

  private static void client() throws Exception {
    Process peer = peer("peer-server");
    try {
      FutureTask<String> ready =
          new FutureTask<>(peer.inputReader(StandardCharsets.UTF_8)::readLine);
      Thread.startVirtualThread(ready);
      String address = ready.get(PEER_TIMEOUT_SECONDS, TimeUnit.SECONDS);
      if (address == null) {
        finish(peer);
        throw new IllegalStateException("SOFARPC peer did not publish its address");
      }
      call(address);
      peer.getOutputStream().close();
      finish(peer);
    } finally {
      if (peer.isAlive()) {
        peer.destroyForcibly();
      }
    }
  }

  private static void peerServer() throws Exception {
    PrintStream ready = System.out;
    System.setOut(System.err);
    ready.println(serve());
    ready.flush();
    ScenarioLifecycle.waitForEof();
  }

  private static Process peer(String... args) throws IOException {
    // Pass the classpath, not the measured JVM's agent flags or SDK launcher.
    List<String> command = new ArrayList<>();
    command.add(Path.of(System.getProperty("java.home"), "bin", "java").toString());
    command.add("-cp");
    command.add(System.getProperty("java.class.path"));
    command.add(SofaRpcScenario.class.getName());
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
      if (!peer.waitFor(PEER_TIMEOUT_SECONDS, TimeUnit.SECONDS)) {
        throw new IllegalStateException("SOFARPC peer timed out");
      }
      if (peer.exitValue() != 0) {
        throw new IllegalStateException("SOFARPC peer failed: " + peer.exitValue());
      }
    } finally {
      if (peer.isAlive()) {
        peer.destroyForcibly();
      }
    }
  }

  public static final class EchoProvider implements SofaRpcEcho {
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
