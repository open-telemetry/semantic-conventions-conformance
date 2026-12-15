/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
package io.opentelemetry.conformance.rpc;

import io.grpc.Channel;
import io.grpc.ManagedChannel;
import io.grpc.ManagedChannelBuilder;
import io.grpc.MethodDescriptor;
import io.grpc.Server;
import io.grpc.ServerBuilder;
import io.grpc.ServerServiceDefinition;
import io.grpc.Status;
import io.grpc.StatusRuntimeException;
import io.grpc.netty.shaded.io.grpc.netty.NettyServerBuilder;
import io.grpc.stub.ClientCalls;
import io.grpc.stub.ServerCalls;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;
import java.util.function.UnaryOperator;

/** A deterministic unary gRPC workload; neither side initializes instrumentation. */
public final class GrpcWorkload {
  private static final String SERVICE = "conformance.Echo";
  private static final MethodDescriptor.Marshaller<byte[]> MARSHALLER =
      new MethodDescriptor.Marshaller<>() {
        @Override
        public InputStream stream(byte[] value) {
          return new ByteArrayInputStream(value);
        }

        @Override
        public byte[] parse(InputStream input) {
          try {
            return input.readAllBytes();
          } catch (IOException e) {
            throw new IllegalStateException(e);
          }
        }
      };
  private static final MethodDescriptor<byte[], byte[]> SUCCESS = method("Success");
  private static final MethodDescriptor<byte[], byte[]> FAILURE = method("Failure");

  private GrpcWorkload() {}

  private static MethodDescriptor<byte[], byte[]> method(String name) {
    return MethodDescriptor.<byte[], byte[]>newBuilder()
        .setType(MethodDescriptor.MethodType.UNARY)
        .setFullMethodName(MethodDescriptor.generateFullMethodName(SERVICE, name))
        .setRequestMarshaller(MARSHALLER)
        .setResponseMarshaller(MARSHALLER)
        .build();
  }

  public static Server startServer(UnaryOperator<ServerBuilder<?>> customize) throws IOException {
    ServerServiceDefinition service =
        ServerServiceDefinition.builder(SERVICE)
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
    return customize
        .apply(NettyServerBuilder.forAddress(new InetSocketAddress("127.0.0.1", 0)))
        .addService(service)
        .build()
        .start();
  }

  public static void call(int port, UnaryOperator<ManagedChannelBuilder<?>> customize)
      throws InterruptedException {
    ManagedChannel channel =
        customize.apply(ManagedChannelBuilder.forAddress("127.0.0.1", port).usePlaintext()).build();
    try {
      Channel timedChannel = channel;
      byte[] request = "hello".getBytes(StandardCharsets.UTF_8);
      byte[] response =
          ClientCalls.blockingUnaryCall(
              timedChannel,
              SUCCESS,
              io.grpc.CallOptions.DEFAULT.withDeadlineAfter(10, TimeUnit.SECONDS),
              request);
      if (!java.util.Arrays.equals(request, response)) {
        throw new AssertionError("incorrect echo response");
      }
      try {
        ClientCalls.blockingUnaryCall(
            timedChannel,
            FAILURE,
            io.grpc.CallOptions.DEFAULT.withDeadlineAfter(10, TimeUnit.SECONDS),
            request);
        throw new AssertionError("expected INVALID_ARGUMENT");
      } catch (StatusRuntimeException e) {
        if (e.getStatus().getCode() != Status.Code.INVALID_ARGUMENT) {
          throw e;
        }
      }
    } finally {
      channel.shutdownNow().awaitTermination(10, TimeUnit.SECONDS);
    }
  }
}
