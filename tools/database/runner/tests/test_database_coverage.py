# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Recognising database client spans."""

from __future__ import annotations

import pytest

from database_conformance import classify_span
from database_conformance._coverage import classifier


@pytest.mark.parametrize("kind", ["client", "CLIENT", "SPAN_KIND_CLIENT"])
def test_postgresql_client_span_uses_the_vendor_refinement(kind: str) -> None:
    assert classify_span("SELECT", kind, {"db.system.name": "postgresql"}) == {
        "postgresql.client.operation"
    }


def test_legacy_system_identifies_only_client_spans_without_adding_attributes() -> None:
    attributes = {"db.system": "postgresql"}
    assert classify_span("SELECT", "CLIENT", attributes) == {
        "postgresql.client.operation"
    }
    assert attributes == {"db.system": "postgresql"}
    assert classify_span("SELECT", "SERVER", attributes) == set()


@pytest.mark.parametrize(
    ("system", "expected"),
    [("redis", {"redis.client.operation"}), ("unknown", set()), (None, set())],
)
def test_present_system_name_takes_precedence_over_legacy_system(
    system: str | None, expected: set[str]
) -> None:
    attributes = {"db.system": "postgresql", "db.system.name": system}
    assert classify_span("SELECT", "CLIENT", attributes) == expected


def test_mariadb_client_span_uses_the_vendor_refinement() -> None:
    assert classify_span(
        "SELECT", "CLIENT", {"db.system.name": "mariadb"}
    ) == {"mariadb.client.operation"}


def test_oracle_client_span_uses_the_vendor_refinement() -> None:
    assert classify_span(
        "SELECT", "CLIENT", {"db.system.name": "oracle.db"}
    ) == {"oracle.db.client.operation"}


def test_redis_client_span_uses_the_vendor_refinement() -> None:
    assert classify_span("GET", "CLIENT", {"db.system.name": "redis"}) == {
        "redis.client.operation"
    }


def test_elasticsearch_client_span_uses_the_vendor_refinement() -> None:
    assert classify_span(
        "search", "CLIENT", {"db.system.name": "elasticsearch"}
    ) == {"elasticsearch.client.operation"}


def test_opensearch_uses_generic_database_conventions() -> None:
    classify = classifier({"spans": {"db.client.operation": {"kind": "client"}}})
    assert classify("search", "CLIENT", {"db.system.name": "opensearch"}) == {
        "db.client.operation"
    }
    assert classify("search", "SERVER", {"db.system.name": "opensearch"}) == set()
    assert classifier({"spans": {}})(
        "search", "CLIENT", {"db.system.name": "opensearch"}
    ) == set()


def test_hbase_client_span_uses_the_vendor_refinement() -> None:
    assert classify_span(
        "Get items", "CLIENT", {"db.system.name": "hbase"}
    ) == {"hbase.client.operation"}


@pytest.mark.parametrize("kind", ["client", "server", None])
def test_hbase_classifier_requires_a_registered_client_span_type(
    kind: str | None,
) -> None:
    classify = classifier(
        {"spans": {"hbase.client.operation": {"kind": kind}} if kind else {}}
    )
    assert classify("Get items", "CLIENT", {"db.system.name": "hbase"}) == (
        {"hbase.client.operation"} if kind == "client" else set()
    )


def test_mongodb_client_span_uses_the_vendor_refinement() -> None:
    assert classify_span("find items", "CLIENT", {"db.system.name": "mongodb"}) == {
        "mongodb.client.operation"
    }


def test_an_unsupported_database_system_is_not_classified() -> None:
    assert (
        classify_span("SELECT", "CLIENT", {"db.system.name": "sqlite"}) == set()
    )


def test_sql_server_client_span_uses_the_vendor_refinement() -> None:
    assert classify_span(
        "SELECT", "CLIENT", {"db.system.name": "microsoft.sql_server"}
    ) == {"microsoft.sql_server.client.operation"}


def test_cassandra_client_span_uses_the_vendor_refinement() -> None:
    assert classify_span(
        "SELECT", "CLIENT", {"db.system.name": "cassandra"}
    ) == {"cassandra.client.operation"}


def test_clickhouse_client_span_uses_the_generic_database_type() -> None:
    assert classify_span(
        "SELECT", "CLIENT", {"db.system.name": "clickhouse"}
    ) == {"db.client.operation"}


def test_couchbase_uses_generic_database_client_type() -> None:
    classify = classifier({"spans": {"db.client.operation": {"kind": "client"}}})
    assert classify("get", "CLIENT", {"db.system.name": "couchbase"}) == {
        "db.client.operation"
    }
    assert classify("get", "CLIENT", {"db.system.name": "couchdb"}) == set()
    assert classify("get", "INTERNAL", {"db.system.name": "couchbase"}) == set()


def test_mysql_client_span_uses_the_vendor_refinement() -> None:
    assert classify_span(
        "SELECT", "CLIENT", {"db.system.name": "mysql"}
    ) == {"mysql.client.operation"}


@pytest.mark.parametrize("kind", [None, "server", "client"])
def test_mysql_classifier_requires_a_client_type_in_the_registry(
    kind: str | None,
) -> None:
    classify = classifier(
        {"spans": {} if kind is None else {"mysql.client.operation": {"kind": kind}}}
    )

    assert classify("SELECT", "CLIENT", {"db.system.name": "mysql"}) == (
        {"mysql.client.operation"} if kind == "client" else set()
    )


def test_a_span_without_a_database_system_is_not_a_database_span() -> None:
    assert (
        classify_span("GET", "CLIENT", {"http.request.method": "GET"}) == set()
    )


def test_classification_results_do_not_share_mutable_state() -> None:
    classify_span("SELECT", "CLIENT", {"db.system.name": "postgresql"}).clear()

    assert classify_span("SELECT", "CLIENT", {"db.system.name": "postgresql"}) == {
        "postgresql.client.operation"
    }


def test_a_span_of_an_unrelated_kind_is_not_a_database_client_span() -> None:
    attributes = {"db.system.name": "postgresql"}

    assert classify_span("SELECT", "INTERNAL", attributes) == set()
    assert classify_span("SELECT", "SERVER", attributes) == set()
    assert classify_span("SELECT", "PRODUCER", attributes) == set()


def test_classifier_only_returns_registered_client_types_in_the_registry() -> None:
    classify = classifier(
        {
            "spans": {
                "elasticsearch.client.operation": {"kind": "client"},
                "postgresql.client.operation": {"kind": "server"},
                "mongodb.client.operation": {"kind": "client"},
                "redis.client.operation": {"kind": "client"},
            }
        }
    )

    assert classify("SELECT", "CLIENT", {"db.system.name": "postgresql"}) == set()
    assert classify("SELECT", "CLIENT", {"db.system.name": "mariadb"}) == set()
    assert classify("find items", "CLIENT", {"db.system.name": "mongodb"}) == {
        "mongodb.client.operation"
    }
    assert classify("GET", "CLIENT", {"db.system.name": "redis"}) == {
        "redis.client.operation"
    }
    assert classify("search", "CLIENT", {"db.system.name": "elasticsearch"}) == {
        "elasticsearch.client.operation"
    }


def test_classifier_does_not_return_unresolved_elasticsearch_types() -> None:
    classify = classifier({"spans": {"db.client.operation": {"kind": "client"}}})

    assert classify("search", "CLIENT", {"db.system.name": "elasticsearch"}) == set()
