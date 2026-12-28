# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""The same nested run with a result-only, process-isolated delegate.

The delegate makes a real SDK call to the same deterministic mock server, but
returns only the result text, not its token usage. It runs under Python's
isolated mode rather than the caller's auto-instrumentation launcher, modeling
an opaque remote child whose telemetry is not available to the caller. This
is not an A2A protocol conformance or distributed trace propagation test.
"""

import subprocess
import sys
from pathlib import Path

from agents import function_tool
from nested_agent import run_nested_agent


@function_tool(failure_error_function=None)
def search(query: str) -> str:
    """Delegate search to an agent returning only the result text."""
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            str(Path(__file__).with_name("_opaque_delegate.py")),
            query,
        ],
        check=True,
        # Leave stderr alone so a delegate failure shows up in the run log.
        stdout=subprocess.PIPE,
        text=True,
        timeout=30,
    )
    return result.stdout.strip()


if __name__ == "__main__":
    run_nested_agent(search)
