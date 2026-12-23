# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: client-side cache miss followed by a cache hit.

Repeats each of a non-streaming Responses call, a streaming chat completion,
and an embeddings call against LiteLLM's in-memory local cache. The
non-streaming call uses the Responses API so the mock server returns cached,
cache-write, and reasoning token details on both the miss and the replay.
"""

import asyncio
from typing import Any

import litellm
from litellm.caching.caching import Cache
from litellm.litellm_core_utils.logging_worker import GLOBAL_LOGGING_WORKER
from litellm.litellm_core_utils.thread_pool_executor import executor

RESPONSES_REQUEST: dict[str, Any] = {
    "model": "openai/gpt-4o-mini",
    "instructions": "You are a helpful assistant.",
    "input": "Summarize response caching.",
    "max_output_tokens": 100,
    "temperature": 0.5,
}

STREAMING_REQUEST: dict[str, Any] = {
    "model": "openai/gpt-4o-mini",
    "messages": [
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": "Stream a summary of response caching."},
    ],
    "max_tokens": 100,
    "temperature": 0.5,
    "stream": True,
    "stream_options": {"include_usage": True},
}

EMBEDDING_REQUEST: dict[str, Any] = {
    "model": "openai/text-embedding-3-small",
    "input": ["Cache this embedding."],
    "encoding_format": "float",
    "dimensions": 256,
}


def _check_cache_hit(label: str, response: object, *, expected: bool) -> None:
    hidden = getattr(response, "_hidden_params", None)
    if not isinstance(hidden, dict):
        raise RuntimeError(f"{label}: response carries no _hidden_params")
    actual = hidden.get("cache_hit") is True
    if actual is not expected:
        raise RuntimeError(
            f"{label}: expected cache_hit={expected}, got {actual}"
        )


def run() -> None:
    previous_cache = litellm.cache
    litellm.cache = Cache(type="local")
    try:
        for attempt in range(2):
            response = litellm.responses(**RESPONSES_REQUEST)
            _check_cache_hit("responses", response, expected=attempt == 1)

        for attempt in range(2):
            stream = litellm.completion(**STREAMING_REQUEST)
            _check_cache_hit("streaming", stream, expected=attempt == 1)
            for _ in stream:
                pass

        for attempt in range(2):
            embedding = litellm.embedding(**EMBEDDING_REQUEST)
            _check_cache_hit("embedding", embedding, expected=attempt == 1)
    finally:
        litellm.cache = previous_cache
        # shut down the thread pool executor to ensure all instrumentation callbacks are completed
        executor.shutdown(wait=True)


async def _flush_async_cache_write() -> None:
    # LiteLLM writes to the cache from async post-call logging tasks.
    await asyncio.sleep(0)
    await GLOBAL_LOGGING_WORKER.flush()


async def arun() -> None:
    previous_cache = litellm.cache
    litellm.cache = Cache(type="local")
    try:
        for attempt in range(2):
            response = await litellm.aresponses(**RESPONSES_REQUEST)
            _check_cache_hit("responses", response, expected=attempt == 1)
            await _flush_async_cache_write()

        for attempt in range(2):
            stream = await litellm.acompletion(**STREAMING_REQUEST)
            _check_cache_hit("streaming", stream, expected=attempt == 1)
            async for _ in stream:
                pass
            await _flush_async_cache_write()

        for attempt in range(2):
            embedding = await litellm.aembedding(**EMBEDDING_REQUEST)
            _check_cache_hit("embedding", embedding, expected=attempt == 1)
            await _flush_async_cache_write()
    finally:
        litellm.cache = previous_cache


if __name__ == "__main__":
    run()
