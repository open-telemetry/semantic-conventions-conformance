// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0

"use strict";

const { client, model, system, sampling } = require("./common");

module.exports = async () => {
  await client().messages.create({
    model,
    system,
    messages: [{ role: "user", content: "Say this is a test" }],
    ...sampling,
  });
};
