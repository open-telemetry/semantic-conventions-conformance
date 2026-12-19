# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""HTTP advice policy behavior."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from http_conformance import DOMAIN
from opentelemetry.conformance import check_weaver
from otel_http_test_client import REQUESTS

_POLICIES = Path(__file__).parents[1] / "src/http_conformance/policies"
_HTTP_POLICY_IDS = {
    "http_route_not_present",
    "http_span_name_format",
    "http_url_path_format",
    "required_attribute_not_present",
}


def _contract_query_request() -> tuple[str, str]:
    """The contract's one query request, split into its path and its query.

    Read from the contract rather than repeated here: the policy recognises
    that request by its path, so a path the two sides spell differently would
    leave the `url.query` check firing on nothing and reporting nothing.
    """
    targets = [
        request.path
        for request in REQUESTS
        if request.method == "GET" and "?" in request.path
    ]
    assert len(targets) == 1, f"expected one query request, got {targets}"
    path, _, query = targets[0].partition("?")
    return path, query


_QUERY_PATH, _QUERY_STRING = _contract_query_request()


def _server_span(
    name: str,
    route: str | None = None,
    method: str = "GET",
    path: str = "/health",
    query: str | None = None,
) -> dict[str, Any]:
    attributes: dict[str, object] = {
        "http.request.method": method,
        "url.path": path,
        "url.scheme": "http",
        "client.address": "127.0.0.1",
        "network.protocol.version": "1.1",
        "server.address": "localhost",
    }
    if route is not None:
        attributes["http.route"] = route
    if query is not None:
        attributes["url.query"] = query
    return _span(name, "server", attributes)


def _client_span(name: str, template: str | None = None) -> dict[str, Any]:
    attributes: dict[str, object] = {
        "http.request.method": "GET",
        "network.protocol.version": "1.1",
        "server.address": "example.com",
        "server.port": 443,
        "url.full": "https://example.com/health",
    }
    if template is not None:
        attributes["url.template"] = template
    return _span(name, "client", attributes)


def _span(
    name: str, kind: str, attributes: dict[str, object]
) -> dict[str, Any]:
    return {
        "span": {
            "name": name,
            "kind": kind,
            "attributes": [
                {"name": key, "value": value}
                for key, value in attributes.items()
            ],
        }
    }


@pytest.fixture(scope="module")
def policy_advice(
    tmp_path_factory: pytest.TempPathFactory,
) -> dict[tuple[str, str], dict[str, dict[str, Any]]]:
    check_weaver()
    registry = DOMAIN.registry

    root = tmp_path_factory.mktemp("http-policy")
    input_path = root / "input.json"
    report_dir = root / "report"
    input_path.write_text(
        json.dumps(
            [
                _server_span("GET /health"),
                _server_span(
                    "GET /users/{id}",
                    route="/users/{id}",
                ),
                _server_span("GET"),
                _server_span(
                    "POST",
                    route="/users/{id}",
                    method="POST",
                ),
                _client_span("HTTP GET"),
                _server_span("POST /wrong-method"),
                _server_span(
                    "GET /users/123",
                    route="/users/{id}",
                ),
                _client_span(
                    "GET /users/123",
                    template="/users/{id}",
                ),
                _server_span(
                    "GET /users/{query}",
                    route="/users/{query}",
                    path=_QUERY_PATH,
                ),
                _server_span(
                    "GET /users/{prefixed_query}",
                    route="/users/{prefixed_query}",
                    path=f"/index.php{_QUERY_PATH}",
                ),
                _server_span(
                    "GET /users/{with_query}",
                    route="/users/{with_query}",
                    path=_QUERY_PATH,
                    query=_QUERY_STRING,
                ),
                _server_span(
                    "GET /users/{leaked_query}",
                    route="/users/{leaked_query}",
                    path=f"{_QUERY_PATH}?{_QUERY_STRING}",
                ),
                _server_span(
                    "GET /users/{leaked_with_query}",
                    route="/users/{leaked_with_query}",
                    path=f"{_QUERY_PATH}?{_QUERY_STRING}",
                    query=_QUERY_STRING,
                ),
                _server_span(
                    "GET /users/{query_free}",
                    route="/users/{query_free}",
                    path="/users/123",
                ),
                _server_span(
                    "GET /users/{prefix_match}",
                    route="/users/{prefix_match}",
                    path=f"{_QUERY_PATH}7",
                ),
                _server_span(
                    "GET /users/{encoded_question_mark}",
                    route="/users/{encoded_question_mark}",
                    path=f"{_QUERY_PATH}%3Fname",
                ),
                _server_span(
                    "GET /users/{other_query}",
                    route="/users/{other_query}",
                    path=f"/users/123?{_QUERY_STRING}",
                ),
            ]
        ),
        encoding="utf-8",
    )

    result = subprocess.run(
        [
            "weaver",
            "registry",
            "live-check",
            "--quiet",
            "--v2",
            "--search-all-attributes",
            "--registry",
            str(registry),
            "--input-source",
            str(input_path),
            "--advice-policies",
            str(_POLICIES),
            "--format",
            "json",
            "--fail-on",
            "none",
            "--no-stream",
            "--output",
            str(report_dir),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr

    report: dict[str, Any] = json.loads(
        (report_dir / "live_check.json").read_text(encoding="utf-8")
    )
    return {
        (span["kind"], span["name"]): {
            advice["id"]: advice
            for advice in span["live_check_result"]["all_advice"]
            if advice["id"] in _HTTP_POLICY_IDS
        }
        for sample in report["samples"]
        if (span := sample.get("span")) is not None
    }


def test_server_target_without_route_reports_route_evidence_only(
    policy_advice: dict[tuple[str, str], dict[str, dict[str, Any]]],
) -> None:
    advice = policy_advice[("server", "GET /health")]

    assert set(advice) == {"http_route_not_present"}
    assert (
        "matched route and target cardinality cannot be verified"
        in advice["http_route_not_present"]["message"]
    )


def test_server_target_matching_route_has_no_finding(
    policy_advice: dict[tuple[str, str], dict[str, dict[str, Any]]],
) -> None:
    assert policy_advice[("server", "GET /users/{id}")] == {}


def test_server_method_without_route_has_no_finding(
    policy_advice: dict[tuple[str, str], dict[str, dict[str, Any]]],
) -> None:
    assert policy_advice[("server", "GET")] == {}


def test_server_method_with_route_reports_the_missing_target(
    policy_advice: dict[tuple[str, str], dict[str, dict[str, Any]]],
) -> None:
    """A matched route is the target the name is meant to carry."""
    advice = policy_advice[("server", "POST")]

    assert set(advice) == {"http_span_name_format"}
    assert (
        "should be named 'POST /users/{id}'"
        in advice["http_span_name_format"]["message"]
    )


def test_client_wrong_method_token_reports_span_name(
    policy_advice: dict[tuple[str, str], dict[str, dict[str, Any]]],
) -> None:
    assert set(policy_advice[("client", "HTTP GET")]) == {
        "http_span_name_format"
    }


def test_wrong_method_prefix_reports_span_name(
    policy_advice: dict[tuple[str, str], dict[str, dict[str, Any]]],
) -> None:
    assert set(policy_advice[("server", "POST /wrong-method")]) == {
        "http_span_name_format"
    }


def test_server_target_mismatch_reports_span_name(
    policy_advice: dict[tuple[str, str], dict[str, dict[str, Any]]],
) -> None:
    assert set(policy_advice[("server", "GET /users/123")]) == {
        "http_span_name_format"
    }


def test_client_target_mismatch_reports_span_name(
    policy_advice: dict[tuple[str, str], dict[str, dict[str, Any]]],
) -> None:
    assert set(policy_advice[("client", "GET /users/123")]) == {
        "http_span_name_format"
    }


@pytest.mark.parametrize("target", ["query", "prefixed_query"])
def test_contract_query_request_requires_url_query(
    policy_advice: dict[tuple[str, str], dict[str, dict[str, Any]]],
    target: str,
) -> None:
    advice = policy_advice[("server", f"GET /users/{{{target}}}")]

    assert set(advice) == {"required_attribute_not_present"}
    assert advice["required_attribute_not_present"]["context"] == {
        "attribute_key": "url.query",
        "kind": "server",
    }
    assert advice["required_attribute_not_present"]["message"] == (
        f"Span 'GET /users/{{{target}}}' is missing conditionally required "
        f"attribute 'url.query' for contract request '{_QUERY_PATH}?{_QUERY_STRING}'"
    )


def test_contract_query_request_with_url_query_has_no_finding(
    policy_advice: dict[tuple[str, str], dict[str, dict[str, Any]]],
) -> None:
    assert policy_advice[("server", "GET /users/{with_query}")] == {}


@pytest.mark.parametrize(
    ("target", "expected"),
    [
        (
            "leaked_query",
            {"required_attribute_not_present", "http_url_path_format"},
        ),
        ("leaked_with_query", {"http_url_path_format"}),
        ("other_query", {"http_url_path_format"}),
    ],
)
def test_query_string_in_url_path_reports_a_leak(
    policy_advice: dict[tuple[str, str], dict[str, dict[str, Any]]],
    target: str,
    expected: set[str],
) -> None:
    advice = policy_advice[("server", f"GET /users/{{{target}}}")]

    assert set(advice) == expected
    assert advice["http_url_path_format"]["context"] == {
        "attribute_key": "url.path",
        "kind": "server",
    }
    if "required_attribute_not_present" in expected:
        assert advice["required_attribute_not_present"]["context"] == {
            "attribute_key": "url.query",
            "kind": "server",
        }


@pytest.mark.parametrize(
    "target", ["query_free", "prefix_match", "encoded_question_mark"]
)
def test_other_paths_do_not_require_url_query(
    policy_advice: dict[tuple[str, str], dict[str, dict[str, Any]]],
    target: str,
) -> None:
    assert policy_advice[("server", f"GET /users/{{{target}}}")] == {}
