// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0

"use strict";

const { chatCompletionsAdapter, request, schema } = require("./common");

module.exports = async (middleware) => {
  const { chat } = await import("@tanstack/ai");
  const req = request();
  await chat({
    ...req,
    adapter: await chatCompletionsAdapter(),
    messages: [{ role: "user", content: "What is the weather in Seattle?" }],
    outputSchema: schema,
    ...(middleware ? { middleware: [middleware] } : {}),
  });
};
