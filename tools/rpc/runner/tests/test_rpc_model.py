# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""The RPC definitions in the pinned upstream registry."""

import pytest

from opentelemetry.conformance import check_weaver
from opentelemetry.conformance._runners import domain, load
from rpc_conformance import DOMAIN


def test_runner_resolves_to_rpc_domain() -> None:
    assert load("rpc-conformance") == DOMAIN.session
    assert domain("rpc-conformance") is DOMAIN


@pytest.fixture(name="model", scope="module")
def _model():
    check_weaver()
    return DOMAIN.coverage_model


@pytest.mark.parametrize("kind", ["client", "server"])
def test_registry_declares_rpc_call(model, kind: str) -> None:
    span_type = f"rpc.call.{kind}"
    assert DOMAIN.classifier(model)(
        "Echo", kind, {"rpc.system.name": "grpc"}
    ) == {span_type}
    span = model["spans"][span_type]
    assert span["kind"] == kind
    assert span["attributes"]["rpc.system.name"] == "required"
    assert (
        span["attributes"]["rpc.method"]
        == "conditionally_required_conditional"
    )
