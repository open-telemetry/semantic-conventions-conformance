# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: a streamed litellm completion.

Same request as inference.py, delivered as a stream. The stream is consumed to
the end: an instrumentation cannot report the response or its token usage
before the last chunk arrives, so a scenario that abandoned the iterator would
measure the abandonment rather than the instrumentation.
"""

import litellm
from litellm.litellm_core_utils.thread_pool_executor import executor

REQUEST = {
    "model": "openai/gpt-4o-mini",
    "messages": [
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": "Say this is a test"},
    ],
    "max_tokens": 100,
    "temperature": 0.5,
    "top_p": 0.9,
    "frequency_penalty": 0.1,
    "presence_penalty": 0.2,
    "stop": ["\n\n"],
    "seed": 42,
    "service_tier": "default",
    "stream": True,
    "stream_options": {"include_usage": True},
}


def run() -> None:
    stream = litellm.completion(**REQUEST)
    for _ in stream:
        pass
    # shut down the thread pool executor to ensure all instrumentation callbacks are completed
    executor.shutdown(wait=True)


async def arun() -> None:
    stream = await litellm.acompletion(**REQUEST)
    async for _ in stream:
        pass


if __name__ == "__main__":
    run()
