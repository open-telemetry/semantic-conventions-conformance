// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0

"use strict";

const { client, model, system } = require("./common");

const IMAGE =
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==";
const DOCUMENT =
  "JVBERi0xLjQKMSAwIG9iago8PC9UeXBlL0NhdGFsb2cvUGFnZXMgMiAwIFI+PgplbmRvYmoKdHJhaWxlcgo8PC9Sb290IDEgMCBSPj4K";

module.exports = async () => {
  const sdk = client();
  const options = { model, system, max_tokens: 100, temperature: 0.5 };
  // The Files API sources need the beta header.
  const headers = { "anthropic-beta": "files-api-2025-04-14" };

  await sdk.messages.create(
    {
      ...options,
      messages: [
        {
          role: "user",
          content: [
            { type: "text", text: "What is in these images?" },
            {
              type: "image",
              source: { type: "base64", media_type: "image/png", data: IMAGE },
            },
            {
              type: "image",
              source: { type: "url", url: "https://example.com/image.png" },
            },
            {
              type: "image",
              source: {
                type: "file",
                file_id: "file_01Y2U724wHRo2D9zsfYpvQhK",
              },
            },
          ],
        },
      ],
    },
    { headers },
  );

  await sdk.messages.create(
    {
      ...options,
      messages: [
        {
          role: "user",
          content: [
            { type: "text", text: "Summarise these documents." },
            {
              type: "document",
              source: {
                type: "base64",
                media_type: "application/pdf",
                data: DOCUMENT,
              },
            },
            {
              type: "document",
              source: { type: "url", url: "https://example.com/document.pdf" },
            },
            {
              type: "document",
              source: {
                type: "text",
                media_type: "text/plain",
                data: "Document text",
              },
            },
            {
              type: "document",
              title: "Reference",
              context: "Use the nested content.",
              source: {
                type: "content",
                content: [
                  { type: "text", text: "Nested text" },
                  {
                    type: "image",
                    source: {
                      type: "url",
                      url: "https://example.com/nested-image.png",
                    },
                  },
                ],
              },
            },
            {
              type: "document",
              source: {
                type: "file",
                file_id: "file_01Y6v8cAFmoHdUxx9G1vVdcJ",
              },
            },
          ],
        },
      ],
    },
    { headers },
  );
};
