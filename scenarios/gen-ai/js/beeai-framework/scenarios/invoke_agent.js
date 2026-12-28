// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0

"use strict";

const {
  ToolCallingAgent,
} = require("beeai-framework/agents/toolCalling/agent");
const { SystemMessage } = require("beeai-framework/backend/message");
const {
  UnconstrainedMemory,
} = require("beeai-framework/memory/unconstrainedMemory");
const { chatModel } = require("./common");

module.exports = async () => {
  const memory = new UnconstrainedMemory();
  await memory.add(new SystemMessage("You are a helpful assistant."));
  const agent = new ToolCallingAgent({
    llm: chatModel({ maxTokens: 100, temperature: 0.5 }),
    memory,
    tools: [],
    meta: {
      name: "weather_assistant",
      description: "A helpful assistant.",
    },
  });
  await agent.run({ prompt: "Say this is a test" });
};
