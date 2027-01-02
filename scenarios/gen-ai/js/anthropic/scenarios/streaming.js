// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0

"use strict";

const { client, model, system, sampling } = require("./common");

module.exports = async () => {
  const stream = client().messages.stream({
    model,
    system,
    messages: [{ role: "user", content: "Say this is a test" }],
    ...sampling,
  });
  for await (const event of stream) {
    void event;
  }
};
