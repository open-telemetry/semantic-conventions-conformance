// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0

"use strict";

const { client, tool } = require("./common");
module.exports = async () => {
  const sdk = client();
  const messages = [
    { role: "system", content: "You are a helpful assistant." },
    { role: "user", content: "What's the weather in Seattle today?" },
  ];
  const options = {
    model: "gpt-4o-mini",
    tools: [tool],
    max_tokens: 100,
    temperature: 0.5,
  };
  const first = await sdk.chat.completions.create({
    ...options,
    messages,
    tool_choice: "auto",
  });
  const assistant = first.choices[0].message;
  if (!assistant.tool_calls?.length) {
    throw new Error("Expected at least one tool call in the first turn");
  }
  messages.push(assistant);
  for (const call of assistant.tool_calls) {
    if (typeof call.id !== "string" || !call.id) {
      throw new Error("Missing tool call ID");
    }
    if (call.function.name !== "get_current_weather") {
      throw new Error("Expected a get_current_weather tool call");
    }
    const { location } = JSON.parse(call.function.arguments);
    if (typeof location !== "string" || !location) {
      throw new Error("Expected a non-empty location argument");
    }
    messages.push({
      role: "tool",
      content: `70 degrees and sunny in ${location}`,
      tool_call_id: call.id,
    });
  }
  await sdk.chat.completions.create({ ...options, messages });
};
