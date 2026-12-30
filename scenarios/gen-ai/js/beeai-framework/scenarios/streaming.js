// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0

"use strict";

const { chatModel, messages, sampling } = require("./common");

module.exports = async () => {
  await chatModel().create({
    messages: messages(),
    ...sampling,
    stream: true,
  });
};
