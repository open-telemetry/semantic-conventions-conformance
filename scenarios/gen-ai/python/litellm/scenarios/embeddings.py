# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: litellm embeddings.

A different operation, so a different span type, which is why this is its own
program rather than another call inside inference.py. Batched input, an
explicit encoding format and an explicit dimension count, since each is an
attribute the conventions declare for this operation.
"""

import litellm
from litellm.litellm_core_utils.thread_pool_executor import executor

REQUEST = {
    "model": "openai/text-embedding-3-small",
    "input": ["Say this is a test", "And this is another one"],
    "encoding_format": "float",
    "dimensions": 256,
}


def run() -> None:
    litellm.embedding(**REQUEST)
    # shut down the thread pool executor to ensure all instrumentation callbacks are completed
    executor.shutdown(wait=True)


async def arun() -> None:
    await litellm.aembedding(**REQUEST)


if __name__ == "__main__":
    run()
