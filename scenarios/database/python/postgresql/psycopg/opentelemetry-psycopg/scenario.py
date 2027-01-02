# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Runs the shared psycopg workload with the psycopg instrumentation on."""

from __future__ import annotations

import sys
from pathlib import Path

from opentelemetry.instrumentation.psycopg import PsycopgInstrumentor

# Found from this file rather than from `PYTHONPATH`, which a machine that
# already exports one would replace.
sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[3] / "shared/postgresql/psycopg"),
)

from psycopg_workload import run  # noqa: E402

PsycopgInstrumentor().instrument()
run()
