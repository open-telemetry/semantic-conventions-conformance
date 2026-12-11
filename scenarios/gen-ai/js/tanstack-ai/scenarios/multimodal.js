// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0

"use strict";

const { chatCompletionsAdapter, request } = require("./common");

// Only the image exchange is here: openaiChatCompletions does not support
// audio input content blocks in chat messages.
module.exports = async (middleware) => {
  const { chat } = await import("@tanstack/ai");
  const req = request();
  await chat({
    ...req,
    adapter: await chatCompletionsAdapter(),
    messages: [
      {
        role: "user",
        content: [
          { type: "text", content: "What is in this image?" },
          {
            type: "image",
            source: {
              type: "data",
              value:
                "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==",
              mimeType: "image/png",
            },
          },
        ],
      },
    ],
    ...(middleware ? { middleware: [middleware] } : {}),
  });
};
