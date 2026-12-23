# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

import asyncio
import sys
from pathlib import Path

import litellm
from litellm.litellm_core_utils.logging_worker import GLOBAL_LOGGING_WORKER
from litellm.litellm_core_utils.thread_pool_executor import executor

# The shared programs, which sit beside the implementation directories rather
# than in any one of them. Found from this file rather than from `PYTHONPATH`,
# which a machine that already exports one would replace.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scenarios import structured_output  # noqa: E402


async def _main() -> None:
    # Enable LiteLLM's built-in OpenTelemetry v2 instrumentation (selected by
    # LITELLM_OTEL_V2=true). OTel v2 only implements async callbacks, so call
    # the shared scenario's async entry point and drain queued callbacks.
    litellm.callbacks = ["otel"]
    await structured_output.arun()
    # LiteLLM schedules its async logging helpers with asyncio.create_task;
    # wait for them to enqueue into GLOBAL_LOGGING_WORKER before flushing.
    current = asyncio.current_task()
    while True:
        background = {
            current,
            getattr(GLOBAL_LOGGING_WORKER, "_worker_task", None),
            getattr(GLOBAL_LOGGING_WORKER, "_timeout_summary_task", None),
        }
        pending = [
            task
            for task in asyncio.all_tasks()
            if task not in background and not task.done()
        ]
        if not pending:
            break
        _, still_pending = await asyncio.wait(pending, timeout=10)
        await GLOBAL_LOGGING_WORKER.flush()
        if still_pending:
            raise TimeoutError(
                "LiteLLM logging helpers did not finish before shutdown"
            )
    await GLOBAL_LOGGING_WORKER.flush()


asyncio.run(_main())
executor.shutdown(wait=True)
