-- Copyright The OpenTelemetry Authors
-- SPDX-License-Identifier: Apache-2.0

SET SESSION sql_mode = CONCAT_WS(',', NULLIF(@@SESSION.sql_mode, ''), 'NO_ENGINE_SUBSTITUTION');

-- Temporary tables can be writable even when regular tables are read-only.
CREATE TABLE otel_conformance_readiness ENGINE=InnoDB AS SELECT 1 AS id;
DROP TABLE otel_conformance_readiness;

CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY,
    name VARCHAR(255) NOT NULL
) ENGINE=InnoDB;

DROP PROCEDURE IF EXISTS noop;

DELIMITER //

CREATE PROCEDURE noop()
BEGIN
END//

DELIMITER ;
