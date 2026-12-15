# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Backend selectors and their construction and semantic-convention metadata."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from ._cassandra import Cassandra
from ._clickhouse import ClickHouse
from ._container import DatabaseContainer
from ._couchbase import Couchbase
from ._elasticsearch import Elasticsearch
from ._hbase import HBase
from ._mariadb import MariaDB
from ._mongodb import MongoDB
from ._mysql import MySQL
from ._opensearch import OpenSearch
from ._oracle import Oracle
from ._postgres import Postgres
from ._redis import Redis
from ._sql_server import SQLServer


@dataclass(frozen=True)
class BackendRegistration:
    factory: Callable[[], DatabaseContainer]
    system: str
    client_span_type: str


BACKENDS = {
    "cassandra": BackendRegistration(Cassandra, "cassandra", "cassandra.client.operation"),
    "clickhouse": BackendRegistration(
        ClickHouse, "clickhouse", "db.client.operation"
    ),
    "couchbase": BackendRegistration(Couchbase, "couchbase", "db.client.operation"),
    "elasticsearch": BackendRegistration(
        Elasticsearch, "elasticsearch", "elasticsearch.client.operation"
    ),
    "hbase": BackendRegistration(HBase, "hbase", "hbase.client.operation"),
    "mariadb": BackendRegistration(MariaDB, "mariadb", "mariadb.client.operation"),
    "mongodb": BackendRegistration(MongoDB, "mongodb", "mongodb.client.operation"),
    "mysql": BackendRegistration(MySQL, "mysql", "mysql.client.operation"),
    "opensearch": BackendRegistration(OpenSearch, "opensearch", "db.client.operation"),
    "oracle": BackendRegistration(Oracle, "oracle.db", "oracle.db.client.operation"),
    "postgresql": BackendRegistration(
        Postgres, "postgresql", "postgresql.client.operation"
    ),
    "redis": BackendRegistration(Redis, "redis", "redis.client.operation"),
    "sql_server": BackendRegistration(
        SQLServer, "microsoft.sql_server", "microsoft.sql_server.client.operation"
    ),
}
