# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""The psycopg workload every psycopg instrumentation here runs.

Nothing here turns instrumentation on, so its results stay comparable.
"""

from __future__ import annotations

import os

# Not `from psycopg import connect`: an instrumentation may replace that name
# after this module is imported.
import psycopg

from otel_sql_test_client import (
    Batch,
    PreparedQuery,
    Query,
    StoredProcedure,
    selected_scenario,
)


def run() -> None:
    """Run the selected SQL operation."""
    operation = selected_scenario()
    with psycopg.connect(
        os.environ["PSYCOPG_CONNINFO"], autocommit=True
    ) as connection:
        if isinstance(operation, Query):
            connection.execute(operation.sql).fetchall()
        elif isinstance(operation, PreparedQuery):
            connection.execute(
                operation.render_sql(lambda _: "%s"),
                operation.parameters,
                prepare=True,
            ).fetchall()
        elif isinstance(operation, Batch):
            _batch(connection, operation)
        elif isinstance(operation, StoredProcedure):
            # psycopg 3 has no separate stored procedure API.
            connection.execute(operation.sql)


def _batch(connection: psycopg.Connection, operation: Batch) -> None:
    # Leaving the pipeline waits for every result and raises the first error.
    with connection.pipeline():
        cursors = [connection.execute(sql) for sql in operation.statements]
    statuses = [cursor.statusmessage for cursor in cursors]
    if None in statuses:
        raise RuntimeError(f"batch statement without a result: {statuses}")
