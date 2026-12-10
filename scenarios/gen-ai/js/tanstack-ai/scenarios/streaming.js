// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0

"use strict";

const { chatCompletionsAdapter, request, sampling } = require("./common");

module.exports = async (middleware) => {
  const { chat } = await import("@tanstack/ai");
  const req = request();
  const stream = chat({
    ...req,
    adapter: await chatCompletionsAdapter(),
    modelOptions: {
      ...req.modelOptions,
      ...sampling,
    },
    stream: true,
    ...(middleware ? { middleware: [middleware] } : {}),
  });
  for await (const _chunk of stream) {
    // Consume the entire stream so final usage and finish reasons are emitted.
  }
};
