// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0

"use strict";

const { client, model, system } = require("./common");

module.exports = async () => {
  await client().messages.create({
    model,
    system,
    messages: [{ role: "user", content: "What is OpenTelemetry?" }],
    tools: [{ type: "web_search_20250305", name: "web_search", max_uses: 1 }],
    max_tokens: 100,
    temperature: 0.5,
  });
};
