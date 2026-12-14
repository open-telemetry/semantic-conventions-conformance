# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""ClickHouse backend definition."""

from __future__ import annotations

from testcontainers.core.container import DockerContainer

from ._container import BackendSpec, DatabaseContainer

CLICKHOUSE_DATABASE = "conformance"
CLICKHOUSE_USER = "conformance"
CLICKHOUSE_PASSWORD = "conformance"
CLICKHOUSE_PORT = 8123
_CLICKHOUSE_HOSTNAME = "clickhouse"
# renovate: datasource=docker depName=clickhouse/clickhouse-server versioning=docker
CLICKHOUSE_IMAGE = "clickhouse/clickhouse-server:26.9.55.4@sha256:c9055f3234501c2156a366d990e752e247c3fc0ddec914a814b4e93d3dc112f9"

CLICKHOUSE = BackendSpec(
    name="ClickHouse",
    image=CLICKHOUSE_IMAGE,
    port=CLICKHOUSE_PORT,
    database=CLICKHOUSE_DATABASE,
    user=CLICKHOUSE_USER,
    password=CLICKHOUSE_PASSWORD,
    environment=(
        ("CLICKHOUSE_DB", CLICKHOUSE_DATABASE),
        ("CLICKHOUSE_USER", CLICKHOUSE_USER),
        ("CLICKHOUSE_PASSWORD", CLICKHOUSE_PASSWORD),
        ("CLICKHOUSE_DEFAULT_ACCESS_MANAGEMENT", "1"),
    ),
    ready_command=(
        "clickhouse-client",
        # The bootstrap server listens only on loopback.
        f"--host={_CLICKHOUSE_HOSTNAME}",
        "--port=9000",
        f"--user={CLICKHOUSE_USER}",
        f"--password={CLICKHOUSE_PASSWORD}",
        f"--database={CLICKHOUSE_DATABASE}",
        "--query=SELECT 1",
    ),
    schema_copy=None,
    initialize_command=None,
    hostname=_CLICKHOUSE_HOSTNAME,
    startup_timeout_seconds=120.0,
)


class ClickHouse(DatabaseContainer):
    def __init__(self) -> None:
        super().__init__(
            CLICKHOUSE,
            container_factory=DockerContainer,
        )
