# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

import sys
from pathlib import Path

# The shared programs, which sit beside the implementation directories rather
# than in any one of them. Found from this file rather than from `PYTHONPATH`,
# which a machine that already exports one would replace.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ag2.middleware import TelemetryMiddleware  # noqa: E402

from scenarios import automatic_tool_calling  # noqa: E402

# AG2's own telemetry, attached as documented: agent middleware given the
# agent's name. It records message content by default.
automatic_tool_calling.run(
    middleware=[
        TelemetryMiddleware(agent_name=automatic_tool_calling.AGENT_NAME)
    ]
)
