/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
package io.opentelemetry.conformance.scenario;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.lang.invoke.MethodHandles;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.LinkedList;

/** The scenario side of {@code otel-conformance-obi run}'s gate. */
final class ScenarioGate {
  static final String GATE_VARIABLE = "OTEL_CONFORMANCE_GATE";
  private static final byte[] RELEASE = {'1'};

  private ScenarioGate() {}

  /**
   * Reads the named pipe at {@code gate} until the launcher closes it, and fails unless the
   * launcher released the gate first. Returns at once when there is no gate.
   */
  static void waitAtGate(String gate) {
    if (gate == null || gate.isEmpty()) {
      return;
    }

    // OBI's transformer and the application can deadlock if both first load LinkedList during
    // dynamic attachment. OBI starts attaching as soon as the pipe is opened.
    // https://github.com/open-telemetry/opentelemetry-ebpf-instrumentation/issues/4244
    try {
      MethodHandles.lookup().ensureInitialized(LinkedList.class);
    } catch (IllegalAccessException error) {
      throw new IllegalStateException("initializing LinkedList before OBI attachment", error);
    }

    InputStream pipe;
    try {
      pipe = Files.newInputStream(Path.of(gate));
    } catch (IOException error) {
      throw new IllegalStateException("reaching the gate: " + error.getMessage(), error);
    }
    // Use a plain read loop: on JDK 21, readAllBytes() can try to seek a FIFO
    // and fail with "Illegal seek". The database build uses JDK 21 for this class.
    ByteArrayOutputStream received = new ByteArrayOutputStream();
    try (pipe) {
      byte[] buffer = new byte[8];
      for (int read; (read = pipe.read(buffer)) != -1; ) {
        received.write(buffer, 0, read);
      }
    } catch (IOException error) {
      throw new IllegalStateException("waiting at the gate: " + error.getMessage(), error);
    }
    if (!Arrays.equals(received.toByteArray(), RELEASE)) {
      throw new IllegalStateException("the launcher closed the gate without releasing it");
    }
  }
}
