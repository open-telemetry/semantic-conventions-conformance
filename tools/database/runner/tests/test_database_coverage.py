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
        "db.postgresql.client"
    }


def test_mariadb_client_span_uses_the_vendor_refinement() -> None:
    assert classify_span(
        "SELECT", "CLIENT", {"db.system.name": "mariadb"}
    ) == {"db.mariadb.client"}


def test_oracle_client_span_uses_the_vendor_refinement() -> None:
    assert classify_span(
        "SELECT", "CLIENT", {"db.system.name": "oracle.db"}
    ) == {"db.oracledb.client"}


def test_redis_client_span_uses_the_vendor_refinement() -> None:
    assert classify_span("GET", "CLIENT", {"db.system.name": "redis"}) == {
        "db.redis.client"
    }


def test_elasticsearch_client_span_uses_the_vendor_refinement() -> None:
    assert classify_span(
        "search", "CLIENT", {"db.system.name": "elasticsearch"}
    ) == {"db.elasticsearch.client"}


def test_opensearch_uses_generic_database_conventions() -> None:
    classify = classifier({"spans": {"db.client": {"kind": "client"}}})
    assert classify("search", "CLIENT", {"db.system.name": "opensearch"}) == {
        "db.client"
    }
    assert classify("search", "SERVER", {"db.system.name": "opensearch"}) == set()
    assert classifier({"spans": {}})(
        "search", "CLIENT", {"db.system.name": "opensearch"}
    ) == set()


def test_hbase_client_span_uses_the_vendor_refinement() -> None:
    assert classify_span(
        "Get items", "CLIENT", {"db.system.name": "hbase"}
    ) == {"db.hbase.client"}


@pytest.mark.parametrize("kind", ["client", "server", None])
def test_hbase_classifier_requires_a_registered_client_span_type(
    kind: str | None,
) -> None:
    classify = classifier(
        {"spans": {"db.hbase.client": {"kind": kind}} if kind else {}}
    )
    assert classify("Get items", "CLIENT", {"db.system.name": "hbase"}) == (
        {"db.hbase.client"} if kind == "client" else set()
    )


def test_mongodb_client_span_uses_the_vendor_refinement() -> None:
    assert classify_span("find items", "CLIENT", {"db.system.name": "mongodb"}) == {
        "db.mongodb.client"
    }


def test_an_unsupported_database_system_is_not_classified() -> None:
    assert (
        classify_span("SELECT", "CLIENT", {"db.system.name": "sqlite"}) == set()
    )


def test_sql_server_client_span_uses_the_vendor_refinement() -> None:
    assert classify_span(
        "SELECT", "CLIENT", {"db.system.name": "microsoft.sql_server"}
    ) == {"db.sql_server.client"}


def test_cassandra_client_span_uses_the_vendor_refinement() -> None:
    assert classify_span(
        "SELECT", "CLIENT", {"db.system.name": "cassandra"}
    ) == {"db.cassandra.client"}


def test_clickhouse_client_span_uses_the_generic_database_type() -> None:
    assert classify_span(
        "SELECT", "CLIENT", {"db.system.name": "clickhouse"}
    ) == {"db.client"}


def test_couchbase_uses_generic_database_client_type() -> None:
    classify = classifier({"spans": {"db.client": {"kind": "client"}}})
    assert classify("get", "CLIENT", {"db.system.name": "couchbase"}) == {
        "db.client"
    }
    assert classify("get", "CLIENT", {"db.system.name": "couchdb"}) == set()
    assert classify("get", "INTERNAL", {"db.system.name": "couchbase"}) == set()


def test_mysql_client_span_uses_the_vendor_refinement() -> None:
    assert classify_span(
        "SELECT", "CLIENT", {"db.system.name": "mysql"}
    ) == {"db.mysql.client"}


@pytest.mark.parametrize("kind", [None, "server", "client"])
def test_mysql_classifier_requires_a_client_type_in_the_registry(
    kind: str | None,
) -> None:
    classify = classifier(
        {"spans": {} if kind is None else {"db.mysql.client": {"kind": kind}}}
    )

    assert classify("SELECT", "CLIENT", {"db.system.name": "mysql"}) == (
        {"db.mysql.client"} if kind == "client" else set()
    )


def test_a_span_without_a_database_system_is_not_a_database_span() -> None:
    assert (
        classify_span("GET", "CLIENT", {"http.request.method": "GET"}) == set()
    )


def test_classification_results_do_not_share_mutable_state() -> None:
    classify_span("SELECT", "CLIENT", {"db.system.name": "postgresql"}).clear()

    assert classify_span("SELECT", "CLIENT", {"db.system.name": "postgresql"}) == {
        "db.postgresql.client"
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
                "db.elasticsearch.client": {"kind": "client"},
                "db.postgresql.client": {"kind": "server"},
                "db.mongodb.client": {"kind": "client"},
                "db.redis.client": {"kind": "client"},
            }
        }
    )

    assert classify("SELECT", "CLIENT", {"db.system.name": "postgresql"}) == set()
    assert classify("SELECT", "CLIENT", {"db.system.name": "mariadb"}) == set()
    assert classify("find items", "CLIENT", {"db.system.name": "mongodb"}) == {
        "db.mongodb.client"
    }
    assert classify("GET", "CLIENT", {"db.system.name": "redis"}) == {
        "db.redis.client"
    }
    assert classify("search", "CLIENT", {"db.system.name": "elasticsearch"}) == {
        "db.elasticsearch.client"
    }


def test_classifier_does_not_return_unresolved_elasticsearch_types() -> None:
    classify = classifier({"spans": {"db.client": {"kind": "client"}}})

    assert classify("search", "CLIENT", {"db.system.name": "elasticsearch"}) == set()
