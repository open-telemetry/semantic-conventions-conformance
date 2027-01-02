// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0

"use strict";

const { ToolMessage } = require("beeai-framework/backend/message");
const { chatModel, messages, weatherTool } = require("./common");

module.exports = async () => {
  const model = chatModel({ maxTokens: 100, temperature: 0.5 });
  const tool = weatherTool();
  const history = messages("What's the weather in Seattle today?");
  const first = await model.create({
    messages: history,
    tools: [tool],
    toolChoice: "auto",
  });
  const toolCalls = first.getToolCalls();
  if (!toolCalls.length) {
    throw new Error("Expected at least one tool call in the first turn");
  }
  history.push(...first.messages);
  for (const call of toolCalls) {
    const { location } = call.args;
    history.push(
      new ToolMessage({
        type: "tool-result",
        toolCallId: call.toolCallId,
        toolName: call.toolName,
        result: `70 degrees and sunny in ${location}`,
      }),
    );
  }
  await model.create({
    messages: history,
    tools: [tool],
  });
};
