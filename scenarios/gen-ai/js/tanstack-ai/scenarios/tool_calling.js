// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0

"use strict";

const {
  chatCompletionsAdapter,
  request,
  weatherToolConfig,
} = require("./common");

module.exports = async (middleware) => {
  const { chat, toolDefinition } = await import("@tanstack/ai");
  const getCurrentWeather = toolDefinition(weatherToolConfig);
  const adapter = await chatCompletionsAdapter();
  const req = request();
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
      callsById.set(chunk.toolCallId, {
        id: chunk.toolCallId,
        name: chunk.toolCallName ?? chunk.toolName ?? "get_current_weather",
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
  messages.push({
    role: "assistant",
    content: "",
    toolCalls: calls.map((call) => ({
      id: call.id,
      type: "function",
      function: {
        name: call.name,
        arguments:
          call.args ||
          (call.input !== undefined ? JSON.stringify(call.input) : "{}"),
      },
    })),
  });
  for (const call of calls) {
    const parsed =
      call.input ??
      (call.args ? JSON.parse(call.args) : { location: "Seattle" });
    messages.push({
      role: "tool",
      toolCallId: call.id,
      content: `70 degrees and sunny in ${parsed.location || "Seattle"}`,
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
