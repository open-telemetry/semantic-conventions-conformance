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

for _ in $(seq 1 120); do
  if curl -fsS -u Administrator:conformance \
    http://127.0.0.1:8091/pools/default/buckets/conformance |
    python3 -c 'import json, sys; b = json.load(sys.stdin); sys.exit(not (b.get("nodes") and all(n.get("status") == "healthy" for n in b["nodes"]) and b.get("vBucketServerMap", {}).get("vBucketMap")))'; then
    exit 0
  fi
  sleep 1
done
echo "Couchbase bucket did not become ready" >&2
exit 1
