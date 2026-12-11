// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0

"use strict";

const { chatCompletionsAdapter, request, sampling } = require("./common");

module.exports = async (middleware) => {
  const { chat } = await import("@tanstack/ai");
  const req = request();
  await chat({
    ...req,
    adapter: await chatCompletionsAdapter(),
    modelOptions: {
      ...req.modelOptions,
      ...sampling,
    },
    ...(middleware ? { middleware: [middleware] } : {}),
  });
};
