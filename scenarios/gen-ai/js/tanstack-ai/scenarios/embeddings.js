// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0

"use strict";

const { embeddingAdapter } = require("./common");

module.exports = async (middleware) => {
  const { embed } = await import("@tanstack/ai");
  await embed({
    adapter: await embeddingAdapter("text-embedding-3-small"),
    input: ["Say this is a test", "And this is another one"],
    dimensions: 256,
    ...(middleware ? { middleware: [middleware] } : {}),
  });
};
