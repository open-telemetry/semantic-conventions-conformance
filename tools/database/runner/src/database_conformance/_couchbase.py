# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Couchbase local backend definition."""

from testcontainers.core.container import DockerContainer

from ._container import BackendSpec, DatabaseContainer

COUCHBASE_MANAGEMENT_PORT = 8091
COUCHBASE_VIEWS_PORT = 8092
COUCHBASE_KV_PORT = 11210
COUCHBASE_PASSWORD = "conformance"
# renovate: datasource=docker depName=couchbase/server versioning=docker
COUCHBASE_IMAGE = "couchbase/server:community-7.6.2@sha256:982c411ee10f27591acc0fa93bea0396be8be4ef0fa31308afaa85531943dbac"

COUCHBASE = BackendSpec(
    "Couchbase",
    COUCHBASE_IMAGE,
    COUCHBASE_KV_PORT,
    "conformance",
    "Administrator",
    COUCHBASE_PASSWORD,
    environment=(),
    ready_command=("curl", "-fsS", "http://127.0.0.1:8091/pools"),
    schema_copy=("couchbase.sh", "/tmp/otel-conformance-couchbase.sh"),
    initialize_command=("bash", "/tmp/otel-conformance-couchbase.sh"),
    hostname="localhost",
    fixed_ports=(COUCHBASE_MANAGEMENT_PORT, COUCHBASE_VIEWS_PORT, COUCHBASE_KV_PORT),
    startup_timeout_seconds=180,
)


class Couchbase(DatabaseContainer):
    def __init__(self) -> None:
        super().__init__(COUCHBASE, container_factory=DockerContainer)
