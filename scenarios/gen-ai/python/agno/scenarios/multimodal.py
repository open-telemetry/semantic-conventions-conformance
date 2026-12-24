# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: Agno multimodal inputs and image/audio outputs."""

import base64
import os

from agno.media import Audio, File, Image, Video
from agno.models.message import Message
from agno.models.moonshot import MoonShot
from agno.models.openai import OpenAIChat
from agno.models.openai.responses import OpenAIResponses
from agno.models.openrouter import OpenRouter

PNG_BYTES = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4z8AAAAMBAQDJ/pLvAAAAAElFTkSuQmCC"
)
BASE_URL = os.environ["OPENAI_BASE_URL"]
API_KEY = os.environ["OPENAI_API_KEY"]

openrouter = OpenRouter(
    id="gpt-4o",
    api_key=API_KEY,
    base_url=BASE_URL,
    modalities=["text", "image"],
    max_tokens=100,
    temperature=0.5,
)
openrouter.response(
    messages=[
        Message(role="system", content="You are a helpful assistant."),
        Message(
            role="user",
            content="Describe these media items",
            images=[
                Image(url="https://example.com/photo.jpg", format="jpg"),
                Image(content=PNG_BYTES, format="png"),
            ],
            audio=[Audio(content=b"\x00\x01\x02\x03", format="wav")],
            files=[
                File(
                    content=b"%PDF-1.4\nconformance",
                    mime_type="application/pdf",
                    filename="report.pdf",
                ),
            ],
        ),
    ]
)

responses_model = OpenAIResponses(
    id="gpt-4o-mini",
    max_output_tokens=100,
    temperature=0.5,
)
responses_model.response(
    messages=[
        Message(role="system", content="You are a helpful assistant."),
        Message(
            role="user",
            content="Summarize this uploaded file",
            files=[
                File(
                    id="file-conformance-123",
                    mime_type="application/pdf",
                ),
            ],
        ),
    ]
)

moonshot = MoonShot(
    id="kimi-k2.5",
    api_key=API_KEY,
    base_url=BASE_URL,
    max_tokens=100,
    temperature=0.5,
)
moonshot.response(
    messages=[
        Message(role="system", content="You are a helpful assistant."),
        Message(
            role="user",
            content="Describe this video",
            videos=[
                Video(
                    id="ms://video-conformance-123",
                    url="https://example.com/clip.mp4",
                    format="mp4",
                ),
                Video(
                    content=b"\x00\x00\x00\x18ftypmp42",
                    format="mp4",
                ),
            ],
        ),
    ]
)

audio_model = OpenAIChat(
    id="gpt-4o-audio-preview",
    modalities=["text", "audio"],
    audio={"voice": "alloy", "format": "pcm16"},
    max_tokens=100,
    temperature=0.5,
)
audio_model.response(
    messages=[
        Message(role="system", content="You are a helpful assistant."),
        Message(role="user", content="Say this is a test"),
    ]
)
for _ in audio_model.response_stream(
    messages=[
        Message(role="system", content="You are a helpful assistant."),
        Message(role="user", content="Say this is a test"),
    ]
):
    pass
