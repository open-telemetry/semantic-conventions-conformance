# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""MySQL backend definition."""

from __future__ import annotations

from testcontainers.core.container import DockerContainer

from ._container import BackendSpec, DatabaseContainer

MYSQL_DATABASE = "conformance"
MYSQL_USER = "conformance"
MYSQL_PASSWORD = "conformance"
MYSQL_PORT = 3306
# renovate: datasource=docker depName=mysql versioning=docker
MYSQL_IMAGE = "mysql:26.10.0-oraclelinux9@sha256:93c94e990e630c23f5ad4858b2c0484db7679c931b5cde924783c0cdc312223e"

MYSQL = BackendSpec(
    name="MySQL",
    image=MYSQL_IMAGE,
    port=MYSQL_PORT,
    database=MYSQL_DATABASE,
    user=MYSQL_USER,
    password=MYSQL_PASSWORD,
    environment=(
        ("MYSQL_DATABASE", MYSQL_DATABASE),
        ("MYSQL_USER", MYSQL_USER),
        ("MYSQL_PASSWORD", MYSQL_PASSWORD),
        ("MYSQL_RANDOM_ROOT_PASSWORD", "yes"),
    ),
    ready_command=(
        "mysql",
        "--host=127.0.0.1",
        f"--user={MYSQL_USER}",
        f"--password={MYSQL_PASSWORD}",
        f"--database={MYSQL_DATABASE}",
        "--execute="
        "SET SESSION sql_mode = "
        "CONCAT(@@SESSION.sql_mode, ',NO_ENGINE_SUBSTITUTION'); "
        "CREATE TABLE IF NOT EXISTS otel_conformance_readiness "
        "(id INTEGER) ENGINE=InnoDB; "
        "INSERT INTO otel_conformance_readiness VALUES (1); "
        "DROP TABLE otel_conformance_readiness;",
    ),
    schema_copy=("mysql.sql", "/tmp/otel-conformance-mysql.sql"),
    initialize_command=(
        "sh",
        "-c",
        "exec mysql "
        f"--user={MYSQL_USER} "
        f"--database={MYSQL_DATABASE} "
        "--binary-mode < /tmp/otel-conformance-mysql.sql",
    ),
    initialize_environment=(("MYSQL_PWD", MYSQL_PASSWORD),),
    startup_timeout_seconds=120.0,
)


class MySQL(DatabaseContainer):
    def __init__(self) -> None:
        super().__init__(
            MYSQL,
            container_factory=DockerContainer,
        )
