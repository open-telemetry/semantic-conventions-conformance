// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0

"use strict";

const { client, model, system, tool } = require("./common");
const { betaTool } = require("@anthropic-ai/sdk/helpers/beta/json-schema");

module.exports = async () => {
  await client().beta.messages.toolRunner({
    model,
    system,
    messages: [
      { role: "user", content: "What's the weather in Seattle today?" },
    ],
    tools: [
      betaTool({
        name: tool.name,
        description: tool.description,
        inputSchema: tool.input_schema,
        run: ({ location }) => `70 degrees and sunny in ${location}`,
      }),
    ],
    max_tokens: 100,
    temperature: 0.5,
  });
};
