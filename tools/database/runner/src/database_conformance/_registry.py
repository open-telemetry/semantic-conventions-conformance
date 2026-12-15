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
    "cassandra": BackendRegistration(Cassandra, "cassandra", "db.cassandra.client"),
    "clickhouse": BackendRegistration(
        ClickHouse, "clickhouse", "db.client"
    ),
    "couchbase": BackendRegistration(Couchbase, "couchbase", "db.client"),
    "elasticsearch": BackendRegistration(
        Elasticsearch, "elasticsearch", "db.elasticsearch.client"
    ),
    "hbase": BackendRegistration(HBase, "hbase", "db.hbase.client"),
    "mariadb": BackendRegistration(MariaDB, "mariadb", "db.mariadb.client"),
    "mongodb": BackendRegistration(MongoDB, "mongodb", "db.mongodb.client"),
    "mysql": BackendRegistration(MySQL, "mysql", "db.mysql.client"),
    "opensearch": BackendRegistration(OpenSearch, "opensearch", "db.client"),
    "oracle": BackendRegistration(Oracle, "oracle.db", "db.oracledb.client"),
    "postgresql": BackendRegistration(
        Postgres, "postgresql", "db.postgresql.client"
    ),
    "redis": BackendRegistration(Redis, "redis", "db.redis.client"),
    "sql_server": BackendRegistration(
        SQLServer, "microsoft.sql_server", "db.sql_server.client"
    ),
}
