/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
package io.opentelemetry.conformance.rpc.dubbo;

public interface DubboEcho {
  String success(String request);

  String failure();
}
