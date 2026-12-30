// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0

"use strict";

const {
  OpenAIChatModel,
} = require("beeai-framework/adapters/openai/backend/chat");
const {
  OpenAIEmbeddingModel,
} = require("beeai-framework/adapters/openai/backend/embedding");
const {
  SystemMessage,
  UserMessage,
} = require("beeai-framework/backend/message");
const { DynamicTool, StringToolOutput } = require("beeai-framework/tools/base");
const { z } = require("zod");

module.exports = {
  chatModel: (parameters = {}, modelId = "gpt-4o-mini") => {
    const model = new OpenAIChatModel(modelId);
    if (Object.keys(parameters).length > 0) {
      model.config({ parameters });
    }
    return model;
  },
  embeddingModel: (settings = {}, modelId = "text-embedding-3-small") =>
    new OpenAIEmbeddingModel(modelId, settings),
  messages: (prompt = "Say this is a test") => [
    new SystemMessage("You are a helpful assistant."),
    new UserMessage(prompt),
  ],
  sampling: {
    maxTokens: 100,
    temperature: 0.5,
    topP: 0.9,
    frequencyPenalty: 0.1,
    presencePenalty: 0.2,
    stopSequences: ["\n\n"],
    seed: 42,
  },
  weatherSchema: z.object({
    location: z.string(),
    temperature: z.number().int(),
    conditions: z.enum(["sunny", "cloudy", "rainy"]),
  }),
  weatherTool: () =>
    new DynamicTool({
      name: "get_current_weather",
      description: "Get the current weather in a given location",
      inputSchema: z.object({
        location: z.string().describe("The city and state, e.g. Boston, MA"),
      }),
      handler: async ({ location }) =>
        new StringToolOutput(`70 degrees and sunny in ${location}`),
    }),
};
