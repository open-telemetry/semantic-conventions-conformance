# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Recognising RPC call spans."""

import pytest

from rpc_conformance import classify_span


@pytest.mark.parametrize(
    ("kind", "expected"),
    [
        ("client", "rpc.call.client"),
        ("CLIENT", "rpc.call.client"),
        ("SPAN_KIND_CLIENT", "rpc.call.client"),
        ("server", "rpc.call.server"),
        ("SERVER", "rpc.call.server"),
        ("SPAN_KIND_SERVER", "rpc.call.server"),
    ],
)
def test_rpc_call_kind(kind: str, expected: str) -> None:
    assert classify_span("Echo", kind, {"rpc.system.name": "grpc"}) == {
        expected
    }


@pytest.mark.parametrize("kind", ["", "INTERNAL", "PRODUCER", "CONSUMER"])
def test_other_kinds_are_not_rpc_calls(kind: str) -> None:
    assert not classify_span("Echo", kind, {"rpc.system.name": "grpc"})


@pytest.mark.parametrize(
    "attributes",
    [
        {},
        {"rpc.system.name": None},
        {"rpc.system": "grpc", "rpc.method": "Echo"},
        {"http.request.method": "POST", "server.address": "example.com"},
    ],
)
def test_other_spans_are_not_rpc_calls(attributes: dict[str, object]) -> None:
    assert not classify_span("Echo", "CLIENT", attributes)
