# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: anthropic messages carrying non-text content.

Two exchanges, one per content kind Anthropic accepts alongside text: images
(base64, URL, and Files API reference) and documents (base64 PDF, URL PDF,
plain text, nested content, and Files API reference). Coverage records
attribute names only, so what this checks is the *shape* of the recorded
content: whether the parts an instrumentation writes into
``gen_ai.input.messages`` validate against the registry schemas.
"""

from anthropic import Anthropic

# A 1x1 transparent PNG and a one-page PDF; nothing under test decodes them.
IMAGE = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk"
    "YPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
)
DOCUMENT = (
    "JVBERi0xLjQKMSAwIG9iago8PC9UeXBlL0NhdGFsb2cvUGFnZXMgMiAwIFI+"
    "PgplbmRvYmoKdHJhaWxlcgo8PC9Sb290IDEgMCBSPj4K"
)
IMAGE_URL = "https://example.com/image.png"
NESTED_IMAGE_URL = "https://example.com/nested-image.png"
DOCUMENT_URL = "https://example.com/document.pdf"
IMAGE_FILE_ID = "file_01Y2U724wHRo2D9zsfYpvQhK"
DOCUMENT_FILE_ID = "file_01Y6v8cAFmoHdUxx9G1vVdcJ"
FILES_BETA_HEADER = {"anthropic-beta": "files-api-2025-04-14"}

client = Anthropic()

client.messages.create(
    model="claude-sonnet-4-20250514",
    system="You are a helpful assistant.",
    messages=[
        {
            "role": "user",
            "content": [
                {"type": "text", "text": "What is in these images?"},
                {
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": "image/png",
                        "data": IMAGE,
                    },
                },
                {
                    "type": "image",
                    "source": {
                        "type": "url",
                        "url": IMAGE_URL,
                    },
                },
                {
                    "type": "image",
                    "source": {
                        "type": "file",
                        "file_id": IMAGE_FILE_ID,
                    },
                },
            ],
        }
    ],
    max_tokens=100,
    extra_body={"temperature": 0.5},
    extra_headers=FILES_BETA_HEADER,
)

client.messages.create(
    model="claude-sonnet-4-20250514",
    system="You are a helpful assistant.",
    messages=[
        {
            "role": "user",
            "content": [
                {"type": "text", "text": "Summarise these documents."},
                {
                    "type": "document",
                    "source": {
                        "type": "base64",
                        "media_type": "application/pdf",
                        "data": DOCUMENT,
                    },
                },
                {
                    "type": "document",
                    "source": {
                        "type": "url",
                        "url": DOCUMENT_URL,
                    },
                },
                {
                    "type": "document",
                    "source": {
                        "type": "text",
                        "media_type": "text/plain",
                        "data": "Document text",
                    },
                },
                {
                    "type": "document",
                    "title": "Reference",
                    "context": "Use the nested content.",
                    "source": {
                        "type": "content",
                        "content": [
                            {"type": "text", "text": "Nested text"},
                            {
                                "type": "image",
                                "source": {
                                    "type": "url",
                                    "url": NESTED_IMAGE_URL,
                                },
                            },
                        ],
                    },
                },
                {
                    "type": "document",
                    "source": {
                        "type": "file",
                        "file_id": DOCUMENT_FILE_ID,
                    },
                },
            ],
        }
    ],
    max_tokens=100,
    extra_body={"temperature": 0.5},
    extra_headers=FILES_BETA_HEADER,
)
