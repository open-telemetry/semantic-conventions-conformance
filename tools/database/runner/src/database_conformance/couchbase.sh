#!/usr/bin/env bash
# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

set -eu

couchbase-cli cluster-init -c 127.0.0.1 \
  --cluster-username Administrator --cluster-password conformance \
  --cluster-ramsize 256 --services data
couchbase-cli bucket-create -c 127.0.0.1 \
  -u Administrator -p conformance --bucket conformance \
  --bucket-type couchbase --bucket-ramsize 100 --bucket-replica 0 --wait
