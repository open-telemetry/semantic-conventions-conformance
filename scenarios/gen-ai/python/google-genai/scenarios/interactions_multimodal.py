# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: google-genai Interactions API multimodal inputs.

Sends inline base64 and URI attachments across image, audio, video, and
document modalities so instrumentations record registry-valid blob and uri
parts on Interactions spans.
"""

from google import genai
from google.genai.interactions import (
    AudioContent,
    DocumentContent,
    ImageContent,
    TextContent,
    UserInputStep,
    VideoContent,
)

# Minimal placeholder payloads; nothing under test decodes them.
IMAGE_B64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk"
    "YPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
)
AUDIO_B64 = "bW9jaw=="
VIDEO_B64 = "bW9jaw=="
DOCUMENT_B64 = (
    "JVBERi0xLjQKMSAwIG9iago8PC9UeXBlL0NhdGFsb2cvUGFnZXMgMiAwIFI+"
    "PgplbmRvYmoKdHJhaWxlcgo8PC9Sb290IDEgMCBSPj4K"
)

client = genai.Client()

client.interactions.create(
    model="gemini-2.5-flash",
    system_instruction="You are a helpful assistant.",
    generation_config={"max_output_tokens": 100, "temperature": 0.5},
    input=[
        UserInputStep(
            type="user_input",
            content=[
                TextContent(
                    type="text",
                    text="Reply with OK if you received all attachments.",
                ),
                ImageContent(
                    type="image",
                    mime_type="image/png",
                    uri="https://example.com/image.png",
                ),
                ImageContent(
                    type="image",
                    mime_type="image/png",
                    data=IMAGE_B64,
                ),
                AudioContent(
                    type="audio",
                    mime_type="audio/wav",
                    uri="https://example.com/audio.wav",
                ),
                AudioContent(
                    type="audio",
                    mime_type="audio/wav",
                    data=AUDIO_B64,
                ),
                VideoContent(
                    type="video",
                    mime_type="video/mp4",
                    uri="https://example.com/video.mp4",
                ),
                VideoContent(
                    type="video",
                    mime_type="video/mp4",
                    data=VIDEO_B64,
                ),
                DocumentContent(
                    type="document",
                    mime_type="application/pdf",
                    uri="https://example.com/document.pdf",
                ),
                DocumentContent(
                    type="document",
                    mime_type="application/pdf",
                    data=DOCUMENT_B64,
                ),
            ],
        )
    ],
)
