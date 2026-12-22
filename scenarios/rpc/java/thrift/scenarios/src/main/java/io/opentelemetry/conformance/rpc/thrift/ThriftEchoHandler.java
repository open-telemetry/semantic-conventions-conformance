/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
package io.opentelemetry.conformance.rpc.thrift;

import org.apache.thrift.TException;

public final class ThriftEchoHandler implements Echo.Iface {
  @Override
  public String success(String request) {
    return request;
  }

  @Override
  public String failure(String request) throws TException {
    throw new IllegalStateException("expected failure");
  }
}
