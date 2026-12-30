// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0

"use strict";

const { Workflow } = require("beeai-framework/workflows/workflow");
const { z } = require("zod");
const { chatModel, messages } = require("./common");

module.exports = async () => {
  const model = chatModel({ maxTokens: 100, temperature: 0.5 });
  const workflow = new Workflow({
    name: "conformance_workflow",
    schema: z.object({
      prompt: z.string(),
      answer: z.string().optional(),
    }),
  }).addStep("answer", async (state) => {
    const response = await model.create({
      messages: messages(state.prompt),
    });
    state.answer = response.getTextContent();
  });
  await workflow.run({ prompt: "Say this is a test" });
};
