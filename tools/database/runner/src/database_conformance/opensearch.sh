#!/bin/sh
# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

set -eu
url=http://127.0.0.1:9200/conformance
curl --fail --silent --show-error -X PUT "$url" \
  -H 'Content-Type: application/json' \
  -d '{"settings":{"number_of_shards":1,"number_of_replicas":0},"mappings":{"properties":{"category":{"type":"keyword"}}}}'
curl --fail --silent --show-error -X PUT "$url/_doc/1?refresh=true" \
  -H 'Content-Type: application/json' -d '{"category":"match"}'
curl --fail --silent --show-error -X PUT "$url/_doc/2?refresh=true" \
  -H 'Content-Type: application/json' -d '{"category":"match"}'
curl --fail --silent --show-error -X PUT "$url/_doc/3?refresh=true" \
  -H 'Content-Type: application/json' -d '{"category":"other"}'
