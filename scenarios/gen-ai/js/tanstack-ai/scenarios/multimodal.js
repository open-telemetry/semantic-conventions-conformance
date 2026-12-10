// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0

"use strict";

const {
  chatCompletionsAdapter,
  responsesAdapter,
  request,
} = require("./common");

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
  await chat({
    ...req,
    adapter: await responsesAdapter("gpt-4o-audio-preview"),
    modelOptions: {
      max_output_tokens: req.modelOptions.max_tokens,
      temperature: req.modelOptions.temperature,
    },
    messages: [
      {
        role: "user",
        content: [
          { type: "text", content: "Repeat what you hear." },
          {
            type: "audio",
            source: {
              type: "data",
              value: "bW9jaw==",
              mimeType: "audio/wav",
            },
          },
        ],
      },
    ],
    ...(middleware ? { middleware: [middleware] } : {}),
  });
};
