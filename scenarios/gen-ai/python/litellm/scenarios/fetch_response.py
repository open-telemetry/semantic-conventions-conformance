# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: create a response and fetch it back by ID.

Uses the Responses API, which is the OpenAI-compatible surface that stores a
response and exposes a follow-up read by ID.
"""

import litellm
from litellm.litellm_core_utils.thread_pool_executor import executor

REQUEST = {
    "model": "openai/gpt-4o-mini",
    "instructions": "You are a helpful assistant.",
    "input": "Say this is a test",
    "max_output_tokens": 100,
    "temperature": 0.5,
}


def run() -> None:
    created = litellm.responses(**REQUEST)
    litellm.get_responses(response_id=created.id, custom_llm_provider="openai")
    # shut down the thread pool executor to ensure all instrumentation callbacks are completed
    executor.shutdown(wait=True)


async def arun() -> None:
    created = await litellm.aresponses(**REQUEST)
    await litellm.aget_responses(
        response_id=created.id, custom_llm_provider="openai"
    )


if __name__ == "__main__":
    run()
