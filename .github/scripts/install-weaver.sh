#!/usr/bin/env bash
set -euo pipefail

. tools/runner/src/opentelemetry/conformance/versions.env
url="https://github.com/open-telemetry/weaver/releases/download"
archive="$RUNNER_TEMP/weaver.tar.xz"
curl -fsSL \
  "$url/$WEAVER_VERSION/weaver-x86_64-unknown-linux-gnu.tar.xz" \
  -o "$archive"
gh attestation verify "$archive" --repo open-telemetry/weaver
sudo tar -xJf "$archive" -C /usr/local/bin --strip-components=1 \
  --wildcards '*/weaver'
weaver --version
