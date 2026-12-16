/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
package io.opentelemetry.conformance.rpc.thrift;

import io.opentelemetry.conformance.scenario.ScenarioLifecycle;
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.List;
import java.util.concurrent.TimeUnit;
import java.util.function.Function;
import java.util.function.UnaryOperator;
import org.apache.thrift.TApplicationException;
import org.apache.thrift.TException;
import org.apache.thrift.TProcessor;
import org.apache.thrift.protocol.TBinaryProtocol;
import org.apache.thrift.server.TServer;
import org.apache.thrift.server.TThreadPoolServer;
import org.apache.thrift.transport.TServerSocket;
import org.apache.thrift.transport.TSocket;
import org.apache.thrift.transport.TTransport;

/** A deterministic unary Thrift workload; neither side initializes instrumentation. */
public final class ThriftWorkload {
  public enum Operation {
    SUCCESS,
    FAILURE
  }

  private ThriftWorkload() {}

  public static void client(Function<Echo.Client, Echo.Iface> customize) throws Exception {
    Process peer = peer("peer-server");
    try {
      BufferedReader output =
          new BufferedReader(new InputStreamReader(peer.getInputStream(), StandardCharsets.UTF_8));
      String portLine = output.readLine();
      if (portLine == null) {
        throw new IllegalStateException("Thrift peer exited before reporting its port");
      }
      call(Integer.parseInt(portLine), customize, Operation.SUCCESS, Operation.FAILURE);
    } finally {
      peer.getOutputStream().close();
      finish(peer);
    }
  }

  public static void server(UnaryOperator<TProcessor> customize, Operation operation)
      throws Exception {
    try (RunningServer server = startServer(customize)) {
      Process peer = peer("peer-client", Integer.toString(server.port()), operation.name());
      finish(peer);
    }
  }

  public static void peerServer() throws Exception {
    try (RunningServer server = startServer(UnaryOperator.identity())) {
      System.out.println(server.port());
      System.out.flush();
      ScenarioLifecycle.waitForEof();
    }
  }

  public static void peerClient(int port, Operation operation) throws Exception {
    call(port, client -> client, operation);
  }

  private static void call(
      int port, Function<Echo.Client, Echo.Iface> customize, Operation... operations)
      throws Exception {
    TTransport transport = new TSocket("127.0.0.1", port, 10_000);
    transport.open();
    try {
      Echo.Iface client = customize.apply(new Echo.Client(new TBinaryProtocol(transport)));
      String request = "hello";
      for (Operation operation : operations) {
        switch (operation) {
          case SUCCESS -> {
            if (!request.equals(client.success(request))) {
              throw new AssertionError("incorrect echo response");
            }
          }
          case FAILURE -> {
            try {
              client.failure(request);
              throw new AssertionError("expected an application exception");
            } catch (TApplicationException e) {
              if (e.getType() != TApplicationException.INTERNAL_ERROR) {
                throw e;
              }
            }
          }
        }
      }
    } finally {
      transport.close();
    }
  }

  private static RunningServer startServer(UnaryOperator<TProcessor> customize) throws TException {
    TServerSocket transport = new TServerSocket(new InetSocketAddress("127.0.0.1", 0));
    TProcessor processor = customize.apply(new Echo.Processor<>(new ThriftEchoHandler()));
    TServer server =
        new TThreadPoolServer(
            new TThreadPoolServer.Args(transport)
                .processor(processor)
                .minWorkerThreads(1)
                .maxWorkerThreads(1));
    Thread thread = new Thread(server::serve, "thrift-server");
    thread.setDaemon(true);
    thread.start();
    return new RunningServer(server, thread, transport.getServerSocket().getLocalPort());
  }

  private static Process peer(String... args) throws IOException {
    java.util.ArrayList<String> command = new java.util.ArrayList<>();
    command.add(Path.of(System.getProperty("java.home"), "bin", "java").toString());
    command.add("-cp");
    command.add(System.getProperty("java.class.path"));
    command.add(ThriftScenario.class.getName());
    command.addAll(List.of(args));
    return new ProcessBuilder(command).redirectError(ProcessBuilder.Redirect.INHERIT).start();
  }

  private static void finish(Process process) throws Exception {
    if (!process.waitFor(30, TimeUnit.SECONDS)) {
      process.destroyForcibly();
      throw new IllegalStateException("Thrift peer timed out");
    }
    if (process.exitValue() != 0) {
      throw new IllegalStateException("Thrift peer failed: " + process.exitValue());
    }
  }

  private static final class RunningServer implements AutoCloseable {
    private final TServer server;
    private final Thread thread;
    private final int port;

    private RunningServer(TServer server, Thread thread, int port) {
      this.server = server;
      this.thread = thread;
      this.port = port;
    }

    private int port() {
      return port;
    }

    @Override
    public void close() throws InterruptedException {
      server.stop();
      thread.join(TimeUnit.SECONDS.toMillis(10));
      if (thread.isAlive()) {
        throw new IllegalStateException("Thrift server did not terminate");
      }
    }
  }
}
