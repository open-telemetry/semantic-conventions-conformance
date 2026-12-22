# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Recognising RPC call spans."""

import pytest

from rpc_conformance import classify_span
from rpc_conformance._coverage import classifier

CLIENT = {"rpc.client.call", "rpc.call.client"}
SERVER = {"rpc.server.call", "rpc.call.server"}


@pytest.mark.parametrize(
    ("kind", "expected"),
    [
        ("client", CLIENT),
        ("CLIENT", CLIENT),
        ("SPAN_KIND_CLIENT", CLIENT),
        ("server", SERVER),
        ("SERVER", SERVER),
        ("SPAN_KIND_SERVER", SERVER),
    ],
)
def test_rpc_call_kind(kind: str, expected: set[str]) -> None:
    assert classify_span("Echo", kind, {"rpc.system.name": "grpc"}) == expected


@pytest.mark.parametrize(
    ("declared", "client", "server"),
    [
        (
            ["rpc.call.client", "rpc.call.server"],
            "rpc.call.client",
            "rpc.call.server",
        ),
        (
            ["rpc.client.call", "rpc.server.call"],
            "rpc.client.call",
            "rpc.server.call",
        ),
    ],
)
def test_classifier_uses_registry_ids(
    declared: list[str], client: str, server: str
) -> None:
    classify = classifier({"spans": {span_id: {} for span_id in declared}})
    attributes = {"rpc.system.name": "grpc"}
    assert classify("Echo", "CLIENT", attributes) == {client}
    assert classify("Echo", "SERVER", attributes) == {server}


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
