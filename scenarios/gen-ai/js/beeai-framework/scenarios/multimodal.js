// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0

"use strict";

const {
  SystemMessage,
  UserMessage,
} = require("beeai-framework/backend/message");
const { chatModel } = require("./common");

module.exports = async () => {
  await chatModel({ maxTokens: 100, temperature: 0.5 }).create({
    messages: [
      new SystemMessage("You are a helpful assistant."),
      new UserMessage([
        { type: "text", text: "What is in this image?" },
        {
          type: "image",
          image:
            "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==",
          mimeType: "image/png",
        },
      ]),
    ],
  });
  await chatModel(
    { maxTokens: 100, temperature: 0.5 },
    "gpt-4o-audio-preview",
  ).create({
    messages: [
      new SystemMessage("You are a helpful assistant."),
      new UserMessage([
        { type: "text", text: "Repeat what you hear." },
        {
          type: "file",
          data: "bW9jaw==",
          mimeType: "audio/wav",
        },
      ]),
    ],
  });
  await chatModel({ maxTokens: 100, temperature: 0.5 }).create({
    messages: [
      new SystemMessage("You are a helpful assistant."),
      new UserMessage([
        { type: "text", text: "Summarize this document." },
        {
          type: "file",
          data: Buffer.from("%PDF-1.4\nconformance").toString("base64"),
          mimeType: "application/pdf",
        },
      ]),
    ],
  });
};
