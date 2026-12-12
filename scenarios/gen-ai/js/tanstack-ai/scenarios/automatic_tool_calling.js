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
  const getCurrentWeather = toolDefinition(weatherToolConfig).server(
    async ({ location }) => `70 degrees and sunny in ${location}`,
  );
  const req = request();
  await chat({
    ...req,
    adapter: await chatCompletionsAdapter(),
    messages: [
      { role: "user", content: "What's the weather in Seattle today?" },
    ],
    tools: [getCurrentWeather],
    ...(middleware ? { middleware: [middleware] } : {}),
  });
};
