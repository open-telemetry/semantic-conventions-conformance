# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance runs against the RPC semantic conventions."""

from pathlib import Path

from opentelemetry.conformance import Domain, require_pin

from ._coverage import classifier, classify_span

_HERE = Path(__file__).parent

DOMAIN = Domain(
    name="rpc-conformance",
    repo="open-telemetry/semantic-conventions",
    ref=require_pin(_HERE / "versions.env", "SEMCONV_REF"),
    classifier=classifier,
)

rpc_session = DOMAIN.session
cli = DOMAIN.cli

__all__ = ["DOMAIN", "classify_span", "cli", "rpc_session"]
