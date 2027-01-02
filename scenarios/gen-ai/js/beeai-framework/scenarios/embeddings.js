// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0

"use strict";

const { embeddingModel } = require("./common");

module.exports = async () => {
  await embeddingModel({ dimensions: 256 }).create({
    values: ["Say this is a test", "And this is another one"],
  });
};
