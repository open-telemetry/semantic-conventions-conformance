// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0

"use strict";

const { generateText } = require("ai");
const { provider, request, weatherTool } = require("./common");
module.exports = async () => {
  const messages = [
    { role: "user", content: "What's the weather in Seattle today?" },
  ];
  const options = {
    ...request(),
    model: provider().chat("gpt-4o-mini"),
    tools: { get_current_weather: weatherTool() },
  };
  const first = await generateText({ ...options, messages });
  if (!first.toolCalls?.length) {
    throw new Error("Expected at least one tool call in the first turn");
  }
  messages.push(...first.response.messages);
  messages.push({
    role: "tool",
    content: first.toolCalls.map((call) => {
      const { location } = call.input;
      if (location === undefined) {
        throw new Error("Missing location argument");
      }
      return {
        type: "tool-result",
        toolCallId: call.toolCallId,
        toolName: call.toolName,
        output: {
          type: "text",
          value: `70 degrees and sunny in ${location}`,
        },
      };
    }),
  });
  await generateText({ ...options, messages });
};
