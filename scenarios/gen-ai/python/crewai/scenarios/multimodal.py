# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: CrewAI Agent.kickoff with multimodal and tool history messages."""

import base64
import json

from crewai import LLM, Agent

PNG_B64 = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4z8AAAAMBAQDJ/pLvAAAAAElFTkSuQmCC"
PDF_B64 = base64.b64encode(b"%PDF-1.4\nconformance").decode("ascii")
AUDIO_B64 = base64.b64encode(b"\x00\x01\x02\x03").decode("ascii")

messages = [
    {
        "role": "user",
        "content": [
            {"type": "text", "text": "Describe these."},
            {
                "type": "image_url",
                "image_url": {"url": "https://example.com/cat.png"},
            },
            {
                "type": "image_url",
                "image_url": {"url": f"data:image/png;base64,{PNG_B64}"},
            },
            {
                "type": "input_audio",
                "input_audio": {"data": AUDIO_B64, "format": "wav"},
            },
            {"type": "file", "file": {"file_id": "file-123"}},
            {
                "type": "file",
                "file": {
                    "file_data": f"data:application/pdf;base64,{PDF_B64}"
                },
            },
        ],
    },
    {
        "role": "assistant",
        "content": None,
        "tool_calls": [
            {
                "id": "call_add_1",
                "type": "function",
                "function": {
                    "name": "add",
                    "arguments": json.dumps({"left": 2, "right": 3}),
                },
            }
        ],
    },
    {"role": "tool", "tool_call_id": "call_add_1", "content": "5"},
    {"role": "user", "content": "Summarize the attachments and tool result."},
]

agent = Agent(
    role="media_assistant",
    goal="Describe attachments",
    backstory="You are a helpful assistant.",
    llm=LLM(model="openai/gpt-4o-mini", temperature=0.5, max_tokens=100),
)

agent.kickoff(messages)
