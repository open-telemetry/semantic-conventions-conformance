# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""DynamoDB Local backend definition."""

from testcontainers.core.container import DockerContainer

from ._container import BackendSpec, DatabaseContainer

# renovate: datasource=docker depName=amazon/dynamodb-local versioning=docker
DYNAMODB_IMAGE = "amazon/dynamodb-local:3.3.2@sha256:6ada631ec7aa5fc83446855eb17233e3dad184fec47477e8140c6c569cfe0c86"

DYNAMODB = BackendSpec(
    name="DynamoDB Local",
    image=DYNAMODB_IMAGE,
    port=8000,
    database="conformance",
    user="local",
    password="",
    environment=(),
    ready_command=(
        "sh",
        "-c",
        'test "$(curl -sS --max-time 2 -o /dev/null -w "%{http_code}" http://127.0.0.1:8000/)" = 400',
    ),
    schema_copy=None,
    initialize_command=None,
)


class DynamoDB(DatabaseContainer):
    def __init__(self) -> None:
        super().__init__(DYNAMODB, container_factory=DockerContainer)
