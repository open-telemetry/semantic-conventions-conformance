# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""What the pinned database registry resolves to."""

from __future__ import annotations

import pytest

from database_conformance import DOMAIN
from opentelemetry.conformance import check_weaver


@pytest.fixture(name="model", scope="module")
def _model():
    check_weaver()
    return DOMAIN.coverage_model


@pytest.mark.parametrize(
    ("system", "span_type"),
    [
        ("cassandra", "cassandra.client.operation"),
        ("clickhouse", "db.client.operation"),
        ("couchbase", "db.client.operation"),
        ("elasticsearch", "elasticsearch.client.operation"),
        ("hbase", "hbase.client.operation"),
        ("mariadb", "mariadb.client.operation"),
        ("microsoft.sql_server", "microsoft.sql_server.client.operation"),
        ("mongodb", "mongodb.client.operation"),
        ("oracle.db", "oracle.db.client.operation"),
        ("mysql", "mysql.client.operation"),
        ("opensearch", "db.client.operation"),
        ("postgresql", "postgresql.client.operation"),
        ("redis", "redis.client.operation"),
    ],
)
def test_the_registry_declares_the_span_types_we_classify(
    model, system: str, span_type: str
) -> None:
    classified = DOMAIN.classifier(model)(
        "SELECT", "client", {"db.system.name": system}
    )

    assert classified == {span_type}
    assert model["spans"][span_type]["kind"] == "client"


def test_the_registry_declares_operation_duration(model) -> None:
    metric = model["metrics"]["db.client.operation.duration"]

    assert metric["attributes"]["db.system.name"] == "required"
