/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
package io.opentelemetry.conformance.rpc.rmi;

import io.opentelemetry.conformance.scenario.ScenarioLifecycle;
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.rmi.Remote;
import java.rmi.RemoteException;
import java.rmi.registry.LocateRegistry;
import java.rmi.server.RMIServerSocketFactory;
import java.rmi.server.UnicastRemoteObject;
import java.util.concurrent.TimeUnit;

/** Runs an RMI workload with the client and server in separate JVMs. */
public final class RmiScenario {
  private static final String HOST = "127.0.0.1";
  private static final String SERVICE = "echo";
  private static final String FAILURE = "echo failed";

  private RmiScenario() {}

  public static void main(String[] args) throws Exception {
    switch (args[0]) {
      case "client" -> runClient(Operation.valueOf(args[1]));
      case "peer-server" ->
          runServer(port -> {
            System.out.println(port);
            System.out.flush();
            ScenarioLifecycle.waitForEof();
          });
      case "peer-client" -> call(Operation.valueOf(args[1]), Integer.parseInt(args[2]));
      default -> throw new IllegalArgumentException("unknown side: " + args[0]);
    }
  }

  public static void server(ProcessBuilder client) throws Exception {
    runServer(port -> {
      client.command().add(Integer.toString(port));
      awaitPeer(client.redirectError(ProcessBuilder.Redirect.INHERIT).start());
    });
  }

  private static void runClient(Operation operation) throws Exception {
    Process peer = startPeerServer();
    try (var stdin = peer.getOutputStream();
        var stdout =
            new BufferedReader(
                new InputStreamReader(peer.getInputStream(), StandardCharsets.UTF_8))) {
      String port = stdout.readLine();
      if (port == null) {
        throw new IllegalStateException("RMI peer did not publish its registry port");
      }
      call(operation, Integer.parseInt(port));
    } finally {
      awaitPeer(peer);
    }
  }

  private static void runServer(ServerAction action) throws Exception {
    System.setProperty("java.rmi.server.hostname", HOST);
    var sockets = new LoopbackSockets();
    var registry = LocateRegistry.createRegistry(0, null, sockets);
    var service = new EchoService();
    try {
      // Share the registry's loopback listener with the exported object.
      var stub = UnicastRemoteObject.exportObject(service, 0, null, sockets);
      try {
        registry.bind(SERVICE, stub);
        action.run(sockets.port);
      } finally {
        UnicastRemoteObject.unexportObject(service, true);
      }
    } finally {
      UnicastRemoteObject.unexportObject(registry, true);
    }
  }

  private static void call(Operation operation, int port) throws Exception {
    var echo = (Echo) LocateRegistry.getRegistry(HOST, port).lookup(SERVICE);
    switch (operation) {
      case SUCCESS -> {
        String request = "hello";
        if (!request.equals(echo.success(request))) {
          throw new AssertionError("incorrect echo response");
        }
      }
      case FAILURE -> {
        try {
          echo.failure();
          throw new AssertionError("expected an RMI service exception");
        } catch (IllegalStateException e) {
          if (!FAILURE.equals(e.getMessage())) {
            throw e;
          }
        }
      }
    }
  }

  private static Process startPeerServer() throws IOException {
    return new ProcessBuilder(
            Path.of(System.getProperty("java.home"), "bin", "java").toString(),
            "-cp",
            System.getProperty("java.class.path"),
            RmiScenario.class.getName(),
            "peer-server")
        .redirectError(ProcessBuilder.Redirect.INHERIT)
        .start();
  }

  private static void awaitPeer(Process peer) throws InterruptedException {
    if (!peer.waitFor(30, TimeUnit.SECONDS)) {
      var descendants = peer.descendants().toList();
      descendants.forEach(ProcessHandle::destroyForcibly);
      // Give a launcher time to reap its child JVM.
      if (descendants.isEmpty() || !peer.waitFor(1, TimeUnit.SECONDS)) {
        peer.destroyForcibly();
      }
      throw new IllegalStateException("RMI peer timed out");
    }
    if (peer.exitValue() != 0) {
      throw new IllegalStateException("RMI peer failed: " + peer.exitValue());
    }
  }

  private enum Operation {
    SUCCESS,
    FAILURE
  }

  @FunctionalInterface
  private interface ServerAction {
    void run(int port) throws Exception;
  }

  public interface Echo extends Remote {
    String success(String request) throws RemoteException;

    void failure() throws RemoteException;
  }

  private static final class EchoService implements Echo {
    @Override
    public String success(String request) {
      return request;
    }

    @Override
    public void failure() {
      throw new IllegalStateException(FAILURE);
    }
  }

  private static final class LoopbackSockets implements RMIServerSocketFactory {
    private int port;

    @Override
    public ServerSocket createServerSocket(int port) throws IOException {
      var socket = new ServerSocket(port, 0, InetAddress.getByName(HOST));
      this.port = socket.getLocalPort();
      return socket;
    }
  }
}
