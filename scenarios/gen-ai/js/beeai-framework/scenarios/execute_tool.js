// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0

"use strict";

const { weatherTool } = require("./common");

module.exports = async () => {
  await weatherTool().run({ location: "Seattle" });
};
