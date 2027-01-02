// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0

"use strict";

const { client, model, system, tool } = require("./common");

module.exports = async () => {
  const sdk = client();
  const messages = [
    { role: "user", content: "What's the weather in Seattle today?" },
  ];
  const options = {
    model,
    system,
    tools: [tool],
    max_tokens: 100,
    temperature: 0.5,
  };
  const first = await sdk.messages.create({ ...options, messages });
  const calls = first.content.filter((block) => block.type === "tool_use");
  if (!calls.length) {
    throw new Error("Expected at least one tool call in the first turn");
  }
  messages.push(
    { role: "assistant", content: first.content },
    {
      role: "user",
      content: calls.map((call) => ({
        type: "tool_result",
        tool_use_id: call.id,
        content: `70 degrees and sunny in ${call.input.location}`,
      })),
    },
  );
  await sdk.messages.create({ ...options, messages });
};
