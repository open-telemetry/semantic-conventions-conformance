# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""OpenSearch backend definition."""

from __future__ import annotations

from testcontainers.core.container import DockerContainer

from ._container import BackendSpec, DatabaseContainer

# renovate: datasource=docker depName=opensearchproject/opensearch versioning=docker
OPENSEARCH_IMAGE = "opensearchproject/opensearch:3.10.1@sha256:02358b2be62b268a404a54581184d027ac0dfa8f875be15fe4c4fa3f8884f464"

OPENSEARCH = BackendSpec(
    name="OpenSearch",
    image=OPENSEARCH_IMAGE,
    port=9200,
    database="conformance",
    user="",
    password="",
    environment=(
        ("discovery.type", "single-node"),
        ("DISABLE_SECURITY_PLUGIN", "true"),
        ("OPENSEARCH_JAVA_OPTS", "-Xms512m -Xmx512m"),
    ),
    ready_command=(
        "sh",
        "-c",
        "curl --fail --silent "
        "'http://127.0.0.1:9200/_cluster/health"
        "?wait_for_status=yellow&timeout=1s' "
        "| grep --quiet '\"timed_out\":false'",
    ),
    schema_copy=("opensearch.sh", "/tmp/otel-conformance-opensearch.sh"),
    initialize_command=("sh", "/tmp/otel-conformance-opensearch.sh"),
    startup_timeout_seconds=120.0,
)


class OpenSearch(DatabaseContainer):
    def __init__(self) -> None:
        super().__init__(OPENSEARCH, container_factory=DockerContainer)
