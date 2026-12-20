/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
package io.opentelemetry.conformance.rpc.armeria;

import com.google.protobuf.StringValue;
import com.linecorp.armeria.client.ClientFactory;
import com.linecorp.armeria.client.grpc.GrpcClientStubFactory;
import com.linecorp.armeria.client.grpc.GrpcClients;
import com.linecorp.armeria.server.Server;
import com.linecorp.armeria.server.grpc.GrpcService;
import io.grpc.CallOptions;
import io.grpc.Channel;
import io.grpc.MethodDescriptor;
import io.grpc.ServerServiceDefinition;
import io.grpc.ServiceDescriptor;
import io.grpc.Status;
import io.grpc.StatusRuntimeException;
import io.grpc.protobuf.ProtoUtils;
import io.grpc.stub.ClientCalls;
import io.grpc.stub.ServerCalls;
import io.opentelemetry.conformance.scenario.ScenarioLifecycle;
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

/** Runs an Armeria gRPC workload with the uninstrumented peer in a separate JVM. */
public final class ArmeriaGrpcScenario {
  private static final String SERVICE = "conformance.Echo";
  private static final MethodDescriptor<StringValue, StringValue> SUCCESS = method("Success");
  private static final MethodDescriptor<StringValue, StringValue> FAILURE = method("Failure");
  private static final ServiceDescriptor DESCRIPTOR =
      new ServiceDescriptor(SERVICE, SUCCESS, FAILURE);

  private ArmeriaGrpcScenario() {}

  public static void main(String[] args) throws Exception {
    switch (args[0]) {
      case "client" -> runClient();
      case "server" -> runServer(false);
      case "peer-server" -> runServer(true);
      case "peer-client" -> call(Integer.parseInt(args[1]));
      default -> throw new IllegalArgumentException("unknown side: " + args[0]);
    }
  }

  private static void runClient() throws Exception {
    Process peer = startPeer("peer-server");
    try (var stdin = peer.getOutputStream();
        var stdout =
            new BufferedReader(
                new InputStreamReader(peer.getInputStream(), StandardCharsets.UTF_8))) {
      String port = stdout.readLine();
      if (port == null) {
        throw new IllegalStateException("Armeria gRPC peer did not publish its port");
      }
      call(Integer.parseInt(port));
    } finally {
      awaitPeer(peer);
    }
  }

  private static void runServer(boolean peer) throws Exception {
    ServerServiceDefinition definition =
        ServerServiceDefinition.builder(DESCRIPTOR)
            .addMethod(
                SUCCESS,
                ServerCalls.asyncUnaryCall((request, response) -> {
                  response.onNext(request);
                  response.onCompleted();
                }))
            .addMethod(
                FAILURE,
                ServerCalls.asyncUnaryCall((request, response) ->
                    response.onError(Status.INVALID_ARGUMENT.asRuntimeException())))
            .build();
    Server server =
        Server.builder()
            .http(new InetSocketAddress("127.0.0.1", 0))
            .service(GrpcService.builder().addService(definition).build())
            .build();
    try {
      server.start().get(10, TimeUnit.SECONDS);
      if (peer) {
        System.out.println(server.activeLocalPort());
        System.out.flush();
        ScenarioLifecycle.waitForEof();
      } else {
        awaitPeer(startPeer("peer-client", Integer.toString(server.activeLocalPort())));
      }
    } finally {
      server.stop().get(10, TimeUnit.SECONDS);
    }
  }

  private static MethodDescriptor<StringValue, StringValue> method(String name) {
    var marshaller = ProtoUtils.marshaller(StringValue.getDefaultInstance());
    return MethodDescriptor.<StringValue, StringValue>newBuilder()
        .setType(MethodDescriptor.MethodType.UNARY)
        .setFullMethodName(MethodDescriptor.generateFullMethodName(SERVICE, name))
        .setRequestMarshaller(marshaller)
        .setResponseMarshaller(marshaller)
        .build();
  }

  private static void call(int port) {
    try (ClientFactory factory = ClientFactory.builder().build()) {
      Channel channel =
          GrpcClients.builder("gproto+h2c://127.0.0.1:" + port)
              .factory(factory)
              // Use the Armeria channel directly with the hand-written method descriptors.
              .clientStubFactory(
                  new GrpcClientStubFactory() {
                    @Override
                    public ServiceDescriptor findServiceDescriptor(Class<?> clientType) {
                      return DESCRIPTOR;
                    }

                    @Override
                    public Channel newClientStub(Class<?> clientType, Channel channel) {
                      return channel;
                    }
                  })
              .build(Channel.class);
      StringValue request = StringValue.of("hello");
      if (!request.equals(unaryCall(channel, SUCCESS, request))) {
        throw new AssertionError("incorrect echo response");
      }
      try {
        unaryCall(channel, FAILURE, request);
        throw new AssertionError("expected INVALID_ARGUMENT");
      } catch (StatusRuntimeException e) {
        if (e.getStatus().getCode() != Status.Code.INVALID_ARGUMENT) {
          throw e;
        }
      }
    }
  }

  private static StringValue unaryCall(
      Channel channel, MethodDescriptor<StringValue, StringValue> method, StringValue request) {
    return ClientCalls.blockingUnaryCall(
        channel, method, CallOptions.DEFAULT.withDeadlineAfter(10, TimeUnit.SECONDS), request);
  }

  private static Process startPeer(String... args) throws IOException {
    List<String> command = new ArrayList<>();
    command.add(Path.of(System.getProperty("java.home"), "bin", "java").toString());
    command.add("-cp");
    command.add(System.getProperty("java.class.path"));
    command.add(ArmeriaGrpcScenario.class.getName());
    command.addAll(List.of(args));
    return new ProcessBuilder(command).redirectError(ProcessBuilder.Redirect.INHERIT).start();
  }

  private static void awaitPeer(Process peer) throws InterruptedException {
    if (!peer.waitFor(30, TimeUnit.SECONDS)) {
      peer.destroyForcibly();
      throw new IllegalStateException("Armeria gRPC peer timed out");
    }
    if (peer.exitValue() != 0) {
      throw new IllegalStateException("Armeria gRPC peer failed: " + peer.exitValue());
    }
  }
}
