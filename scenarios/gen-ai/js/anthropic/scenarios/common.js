// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0

"use strict";

const Anthropic = require("@anthropic-ai/sdk");

module.exports = {
  client: () => new Anthropic(),
  model: "claude-sonnet-4-20250514",
  system: "You are a helpful assistant.",
  sampling: {
    max_tokens: 100,
    temperature: 0.5,
    top_p: 0.9,
    top_k: 10,
    stop_sequences: ["\n\n"],
    service_tier: "auto",
  },
  tool: {
    name: "get_current_weather",
    description: "Get the current weather in a given location",
    input_schema: {
      type: "object",
      properties: {
        location: {
          type: "string",
          description: "The city and state, e.g. Boston, MA",
        },
      },
      required: ["location"],
    },
  },
};
