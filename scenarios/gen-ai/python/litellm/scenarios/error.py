# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: a litellm completion rejected by the server.

Sends the mock server's ``[MOCK_BAD_REQUEST]`` trigger so the request fails
with HTTP 400 and exercises error telemetry (``error.type`` and span status).
"""

import litellm
from litellm.litellm_core_utils.thread_pool_executor import executor

REQUEST = {
    "model": "openai/gpt-4o-mini",
    "messages": [
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": "Trigger [MOCK_BAD_REQUEST]"},
    ],
    "max_tokens": 100,
    "temperature": 0.5,
}


def run() -> None:
    try:
        litellm.completion(**REQUEST)
    except litellm.BadRequestError:
        pass
    else:
        raise RuntimeError("Expected BadRequestError from [MOCK_BAD_REQUEST]")
    finally:
        # shut down the thread pool executor to ensure all instrumentation callbacks are completed
        executor.shutdown(wait=True)


async def arun() -> None:
    try:
        await litellm.acompletion(**REQUEST)
    except litellm.BadRequestError:
        pass
    else:
        raise RuntimeError("Expected BadRequestError from [MOCK_BAD_REQUEST]")


if __name__ == "__main__":
    run()
