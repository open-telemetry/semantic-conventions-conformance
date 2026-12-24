# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: Anthropic non-text input, through langchain.

The same two exchanges as anthropic/scenarios/multimodal.py, images (base64,
URL, and Files API reference) and documents (base64 PDF, URL PDF, plain text,
nested content, and Files API reference), carried as content blocks on a human
message.
"""

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage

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

model = ChatAnthropic(
    model="claude-sonnet-4-20250514",
    max_tokens=100,
    temperature=0.5,
    default_headers={"anthropic-beta": "files-api-2025-04-14"},
)

model.invoke(
    [
        ("system", "You are a helpful assistant."),
        HumanMessage(
            content=[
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
            ]
        ),
    ]
)

model.invoke(
    [
        ("system", "You are a helpful assistant."),
        HumanMessage(
            content=[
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
            ]
        ),
    ]
)
