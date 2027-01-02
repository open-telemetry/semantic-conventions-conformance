// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0

"use strict";

const { chatModel, messages, weatherSchema } = require("./common");

module.exports = async () => {
  await chatModel({ maxTokens: 100, temperature: 0.5 }).createStructure({
    messages: messages("What is the weather in Seattle?"),
    schema: weatherSchema,
  });
};
