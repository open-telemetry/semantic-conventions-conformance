// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0

"use strict";

const {
  chatCompletionsAdapter,
  request,
  weatherToolConfig,
} = require("./common");

module.exports = async (middleware) => {
  const { chat, maxIterations, toolDefinition } = await import("@tanstack/ai");
  const getCurrentWeather = toolDefinition(weatherToolConfig);
  const adapter = await chatCompletionsAdapter();
  // Even a definition without an executor can trigger an automatic error turn.
  const req = { ...request(), agentLoopStrategy: maxIterations(1) };
  const messages = [
    { role: "user", content: "What's the weather in Seattle today?" },
  ];

  const first = await chat({
    ...req,
    adapter,
    messages,
    tools: [getCurrentWeather],
    ...(middleware ? { middleware: [middleware] } : {}),
  });

  const callsById = new Map();
  for (const chunk of first.chunks) {
    if (chunk.type === "TOOL_CALL_START") {
      if (typeof chunk.toolCallId !== "string" || !chunk.toolCallId) {
        throw new Error("Missing tool call ID");
      }
      if (callsById.has(chunk.toolCallId)) {
        throw new Error(`Duplicate tool call ID: ${chunk.toolCallId}`);
      }
      callsById.set(chunk.toolCallId, {
        id: chunk.toolCallId,
        name: chunk.toolCallName ?? chunk.toolName,
        args: "",
        input: undefined,
      });
    } else if (chunk.type === "TOOL_CALL_ARGS") {
      const entry = callsById.get(chunk.toolCallId);
      if (entry && chunk.delta) entry.args += chunk.delta;
    } else if (chunk.type === "TOOL_CALL_END") {
      const entry = callsById.get(chunk.toolCallId);
      if (entry && chunk.input !== undefined) entry.input = chunk.input;
    }
  }

  const calls = Array.from(callsById.values());
  if (calls.length === 0) {
    throw new Error("Expected at least one tool call in the first turn");
  }

  const toolCalls = calls.map((call) => {
    if (call.name !== "get_current_weather") {
      throw new Error("Expected a get_current_weather tool call");
    }
    const serializedArgs =
      call.args || (call.input !== undefined ? JSON.stringify(call.input) : "");
    if (!serializedArgs) {
      throw new Error(`Missing arguments for tool call ${call.name}`);
    }
    return {
      id: call.id,
      type: "function",
      function: {
        name: call.name,
        arguments: serializedArgs,
      },
    };
  });

  messages.push({
    role: "assistant",
    content: "",
    toolCalls,
  });
  for (const call of calls) {
    const parsed = call.input ?? JSON.parse(call.args);
    if (typeof parsed?.location !== "string" || !parsed.location) {
      throw new Error(`Missing location argument for tool call ${call.name}`);
    }
    messages.push({
      role: "tool",
      toolCallId: call.id,
      content: `70 degrees and sunny in ${parsed.location}`,
    });
  }

  await chat({
    ...req,
    adapter,
    messages,
    tools: [getCurrentWeather],
    ...(middleware ? { middleware: [middleware] } : {}),
  });
};
