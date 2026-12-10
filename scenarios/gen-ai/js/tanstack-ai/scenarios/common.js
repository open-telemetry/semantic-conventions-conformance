// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0

"use strict";

module.exports = {
  chatCompletionsAdapter: async (model = "gpt-4o-mini") => {
    const { openaiChatCompletions } = await import("@tanstack/ai-openai");
    return openaiChatCompletions(model, {
      baseURL: process.env.OPENAI_BASE_URL,
    });
  },
  responsesAdapter: async (model = "gpt-4o-mini") => {
    const { openaiText } = await import("@tanstack/ai-openai");
    return openaiText(model, {
      baseURL: process.env.OPENAI_BASE_URL,
    });
  },
  embeddingAdapter: async (model = "text-embedding-3-small") => {
    const { openaiEmbedding } = await import("@tanstack/ai-openai");
    return openaiEmbedding(model, {
      baseURL: process.env.OPENAI_BASE_URL,
    });
  },
  request: () => ({
    threadId: "thread-1",
    systemPrompts: ["You are a helpful assistant."],
    messages: [{ role: "user", content: "Say this is a test" }],
    modelOptions: {
      max_tokens: 100,
      temperature: 0.5,
    },
    stream: false,
  }),
  sampling: {
    top_p: 0.9,
    frequency_penalty: 0.1,
    presence_penalty: 0.2,
    stop: ["\n\n"],
    seed: 42,
  },
  schema: {
    type: "object",
    properties: {
      location: { type: "string" },
      temperature: { type: "integer" },
      conditions: { enum: ["sunny", "cloudy", "rainy"] },
    },
    required: ["location", "temperature", "conditions"],
    additionalProperties: false,
  },
  weatherToolConfig: {
    name: "get_current_weather",
    description: "Get the current weather in a given location",
    inputSchema: {
      type: "object",
      properties: {
        location: {
          type: "string",
          description: "The city and state, e.g. Boston, MA",
        },
      },
      required: ["location"],
      additionalProperties: false,
    },
  },
};
