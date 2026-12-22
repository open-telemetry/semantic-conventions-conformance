# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""GenAI span advice policy behavior around MCP compatibility attributes."""

from __future__ import annotations

import copy
import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from genai_conformance import DOMAIN, write_span_types
from opentelemetry.conformance import check_weaver

_POLICY = (
    Path(__file__).parents[1]
    / "src/genai_conformance/policies/genai_span_validation.rego"
)
_SHAPE_POLICY_IDS = {
    "genai_expected_attribute_missing",
    "genai_span_kind_unexpected",
    "genai_span_name_format",
}


def _span(name: str, kind: str) -> dict[str, Any]:
    return {
        "span": {
            "name": name,
            "kind": kind,
            "attributes": [
                {"name": "mcp.method.name", "value": "tools/call"},
                {"name": "gen_ai.operation.name", "value": "execute_tool"},
                {"name": "gen_ai.tool.name", "value": "get_weather"},
            ],
        }
    }


def _live_check(
    root: Path,
    registry: Path,
    model: dict[str, Any],
    samples: list[dict[str, Any]],
) -> dict[str, Any]:
    input_path = root / "input.json"
    data_dir = root / "data"
    data_dir.mkdir()
    model_path = data_dir / "coverage-model.json"
    report_dir = root / "report"
    input_path.write_text(json.dumps(samples), encoding="utf-8")
    model_path.write_text(json.dumps(model), encoding="utf-8")
    write_span_types(model_path, data_dir / "span-types.json")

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
            str(_POLICY),
            "--advice-data",
            str(data_dir / "*.json"),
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

    return json.loads(
        (report_dir / "live_check.json").read_text(encoding="utf-8")
    )


def _run_policy(
    root: Path,
    registry: Path,
    model: dict[str, Any],
    samples: list[dict[str, Any]],
) -> dict[tuple[str, str], set[str]]:
    report = _live_check(root, registry, model, samples)
    return {
        (span["kind"], span["name"]): {
            advice["id"]
            for advice in span["live_check_result"]["all_advice"]
            if advice["id"] in _SHAPE_POLICY_IDS
        }
        for sample in report["samples"]
        if (span := sample.get("span")) is not None
    }


@pytest.fixture(scope="module")
def policy_advice(
    tmp_path_factory: pytest.TempPathFactory,
) -> tuple[dict[tuple[str, str], set[str]], dict[tuple[str, str], set[str]]]:
    check_weaver()
    registry = DOMAIN.registry
    model = copy.deepcopy(DOMAIN.coverage_model)

    with_mcp = _run_policy(
        tmp_path_factory.mktemp("genai-policy-mcp"),
        registry,
        model,
        [
            _span("tools/call get_weather", "client"),
            _span("tools/call get_weather", "server"),
            _span("wrong get_weather", "internal"),
        ],
    )

    model["spans"].pop("mcp.client", None)
    model["spans"].pop("mcp.server", None)
    without_mcp = _run_policy(
        tmp_path_factory.mktemp("genai-policy-fallback"),
        registry,
        model,
        [_span("tools/call get_weather", "client")],
    )
    return with_mcp, without_mcp


def test_mcp_client_and_server_spans_skip_genai_shape_rules(
    policy_advice: tuple[
        dict[tuple[str, str], set[str]], dict[tuple[str, str], set[str]]
    ],
) -> None:
    with_mcp, _ = policy_advice

    assert with_mcp[("client", "tools/call get_weather")] == set()
    assert with_mcp[("server", "tools/call get_weather")] == set()


def test_internal_span_with_mcp_attribute_keeps_genai_shape_rules(
    policy_advice: tuple[
        dict[tuple[str, str], set[str]], dict[tuple[str, str], set[str]]
    ],
) -> None:
    with_mcp, _ = policy_advice

    assert (
        "genai_span_name_format" in with_mcp[("internal", "wrong get_weather")]
    )


def test_missing_mcp_definitions_keep_genai_shape_rules(
    policy_advice: tuple[
        dict[tuple[str, str], set[str]], dict[tuple[str, str], set[str]]
    ],
) -> None:
    _, without_mcp = policy_advice
    advice = without_mcp[("client", "tools/call get_weather")]

    assert "genai_span_name_format" in advice


def _missing_attributes(
    root: Path,
    registry: Path,
    model: dict[str, Any],
    samples: list[dict[str, Any]],
) -> dict[str, set[str]]:
    """Missing expected attributes per span name."""
    report = _live_check(root, registry, model, samples)
    return {
        span["name"]: {
            advice["context"]["missing_attribute"]
            for advice in span["live_check_result"]["all_advice"]
            if advice["id"] == "genai_expected_attribute_missing"
        }
        for sample in report["samples"]
        if (span := sample.get("span")) is not None
    }


def _operation_span(name: str, kind: str, operation: str) -> dict[str, Any]:
    return {
        "span": {
            "name": name,
            "kind": kind,
            "attributes": [
                {"name": "gen_ai.operation.name", "value": operation},
            ],
        }
    }


def test_workflow_and_runner_require_internal_span_kind(tmp_path: Path) -> None:
    check_weaver()
    registry = DOMAIN.registry
    model = DOMAIN.coverage_model

    operations = ("invoke_workflow", "invoke_runner")
    advice = _run_policy(
        tmp_path,
        registry,
        model,
        [
            _operation_span(operation, kind, operation)
            for operation in operations
            for kind in ("internal", "client")
        ],
    )

    for operation in operations:
        assert "genai_span_kind_unexpected" not in advice[("internal", operation)]
        assert "genai_span_kind_unexpected" in advice[("client", operation)]


@pytest.fixture(scope="module")
def missing_attributes(
    tmp_path_factory: pytest.TempPathFactory,
) -> dict[str, set[str]]:
    check_weaver()
    registry = DOMAIN.registry

    model = {
        "spans": {
            "gen_ai.execute_tool": {
                "kind": "internal",
                "attributes": {"gen_ai.tool.call.id": "recommended"},
            },
            "gen_ai.retrieval": {
                "kind": "internal",
                "attributes": {"gen_ai.retrieval.top_k": "recommended"},
            },
            "gen_ai.retrieval.client": {
                "kind": "client",
                "attributes": {"server.address": "recommended"},
            },
            "gen_ai.invoke_agent.internal": {
                "kind": "internal",
                "attributes": {
                    "gen_ai.usage.input_tokens": "recommended_conditional",
                    "gen_ai.request.model": "recommended_conditional",
                },
            },
        }
    }
    return _missing_attributes(
        tmp_path_factory.mktemp("genai-policy-expected"),
        registry,
        model,
        [
            _operation_span("execute_tool", "internal", "execute_tool"),
            _operation_span("retrieval", "internal", "retrieval"),
            _operation_span("retrieval remote", "client", "retrieval"),
            _operation_span("invoke_agent", "internal", "invoke_agent"),
            _operation_span("invoke_workflow", "internal", "invoke_workflow"),
            _operation_span("invoke_runner", "internal", "invoke_runner"),
        ],
    )


@pytest.mark.parametrize(
    ("span_name", "expected"),
    [
        ("execute_tool", {"gen_ai.tool.call.id"}),
        ("retrieval", {"gen_ai.retrieval.top_k"}),
        ("retrieval remote", {"server.address"}),
    ],
)
def test_span_types_without_a_kind_suffix_are_checked(
    missing_attributes: dict[str, set[str]], span_name: str, expected: set[str]
) -> None:
    assert missing_attributes[span_name] == expected


def test_agent_conditional_recommendations_apply_to_invoke_agent_only(
    missing_attributes: dict[str, set[str]],
) -> None:
    assert missing_attributes["invoke_agent"] == {"gen_ai.usage.input_tokens"}
    assert missing_attributes["invoke_workflow"] == set()
    assert missing_attributes["invoke_runner"] == set()


def _named_span(
    name: str, kind: str, operation: str, **attributes: str | int | bool
) -> dict[str, Any]:
    return {
        "span": {
            "name": name,
            "kind": kind,
            "attributes": [
                {"name": "gen_ai.operation.name", "value": operation},
                *({"name": k, "value": v} for k, v in attributes.items()),
            ],
        }
    }


def test_cached_responses_skip_only_usage_checks(tmp_path: Path) -> None:
    check_weaver()
    inputs = "gen_ai.usage.input_tokens"
    outputs = "gen_ai.usage.output_tokens"
    provider = "gen_ai.provider.name"
    model = {
        "spans": {
            "gen_ai.client.inference": {
                "kind": "client",
                "attributes": {
                    inputs: "recommended",
                    outputs: "recommended",
                    provider: "required",
                },
            },
            "gen_ai.client.embeddings": {
                "kind": "client",
                "attributes": {inputs: "recommended"},
            },
        }
    }
    cached = {"gen_ai.response.cached": True}
    miss = {"gen_ai.response.cached": False}
    prompt_cache = {"gen_ai.usage.cache_read.input_tokens": 10}
    missing = _missing_attributes(
        tmp_path,
        DOMAIN.registry,
        model,
        [
            _named_span("chat", "client", "chat"),
            _named_span("hit", "client", "chat", **cached),
            _named_span("miss", "client", "chat", **miss),
            _named_span("prompt cache", "client", "chat", **prompt_cache),
            _named_span("cached embeddings", "client", "embeddings", **cached),
            _named_span("embeddings", "client", "embeddings"),
        ],
    )

    assert missing["chat"] == {provider, inputs, outputs}
    assert missing["hit"] == {provider}
    assert missing["miss"] == {provider, inputs, outputs}
    assert missing["prompt cache"] == {provider, inputs, outputs}
    assert missing["cached embeddings"] == set()
    assert missing["embeddings"] == {inputs}


@pytest.fixture(scope="module")
def name_advice(
    tmp_path_factory: pytest.TempPathFactory,
) -> dict[tuple[str, str], set[str]]:
    check_weaver()
    registry = DOMAIN.registry

    data_source = {"gen_ai.data_source.id": "notes"}
    return _run_policy(
        tmp_path_factory.mktemp("genai-policy-names"),
        registry,
        DOMAIN.coverage_model,
        [
            _named_span("retrieval", "internal", "retrieval", **data_source),
            _named_span("retrieval", "client", "retrieval", **data_source),
            _named_span(
                "invoke_workflow pipeline",
                "internal",
                "invoke_workflow",
                **{"gen_ai.agent.name": "pipeline"},
            ),
        ],
    )


@pytest.mark.parametrize(
    ("kind", "name", "violates"),
    [
        ("internal", "retrieval", False),
        ("client", "retrieval", True),
        ("internal", "invoke_workflow pipeline", False),
    ],
)
def test_span_name_format_follows_the_registry_template(
    name_advice: dict[tuple[str, str], set[str]],
    kind: str,
    name: str,
    violates: bool,
) -> None:
    assert ("genai_span_name_format" in name_advice[(kind, name)]) is violates



def _advice(samples: list[dict[str, Any]], root: Path) -> list[dict[str, set[str]]]:
    """Per sample, in order: the shape advice ids and the missing attributes."""
    report = _live_check(root, DOMAIN.registry, DOMAIN.coverage_model, samples)
    return [
        {
            "ids": {a["id"] for a in advice},
            "missing": {
                a["context"]["missing_attribute"]
                for a in advice
                if a["id"] == "genai_expected_attribute_missing"
            },
            "templates": {
                a["context"]["template"]
                for a in advice
                if a["id"] == "genai_span_name_format"
            },
        }
        for sample in report["samples"]
        if (span := sample.get("span")) is not None
        for advice in [
            [
                a
                for a in span["live_check_result"]["all_advice"]
                if a["id"] in _SHAPE_POLICY_IDS
            ]
        ]
    ]


@pytest.fixture(scope="module")
def refinement_advice(
    tmp_path_factory: pytest.TempPathFactory,
) -> list[dict[str, set[str]]]:
    check_weaver()
    tool = {"gen_ai.tool.name": "shell"}
    anthropic = {
        "gen_ai.provider.name": "anthropic",
        "gen_ai.request.model": "claude",
    }
    return _advice(
        [
            _named_span(
                "execute_tool shell otelcol",
                "internal",
                "execute_tool",
                **tool,
                **{"process.executable.name": "otelcol"},
            ),
            _named_span(
                "execute_tool shell otelcol", "internal", "execute_tool", **tool
            ),
            _named_span("chat claude", "client", "chat", **anthropic),
            _named_span(
                "chat claude",
                "client",
                "chat",
                **{**anthropic, "gen_ai.provider.name": "openai"},
            ),
            _named_span(
                "execute_tool shell",
                "internal",
                "execute_tool",
                **tool,
                **{"gen_ai.skill.name": "build"},
            ),
            _named_span(
                "chat",
                "client",
                "chat",
                **{"gen_ai.provider.name": "openai", "gen_ai.request.model": ""},
            ),
            _named_span(
                "execute_tool shell",
                "internal",
                "execute_tool",
                **tool,
                **{"process.executable.name": "otelcol"},
            ),
        ],
        tmp_path_factory.mktemp("genai-policy-refinements"),
    )


def test_a_refinement_name_template_applies_to_its_spans(
    refinement_advice: list[dict[str, set[str]]],
) -> None:
    command, plain_tool, *_ = refinement_advice
    assert "genai_span_name_format" not in command["ids"]
    assert plain_tool["templates"] == {"{gen_ai.operation.name} {gen_ai.tool.name}"}


def test_an_ambiguous_refinement_accepts_the_base_name(
    refinement_advice: list[dict[str, set[str]]],
) -> None:
    skill_only = refinement_advice[4]
    assert "genai_span_name_format" not in skill_only["ids"]


def test_a_selected_refinement_does_not_accept_the_base_name(
    refinement_advice: list[dict[str, set[str]]],
) -> None:
    command_with_base_name = refinement_advice[6]
    assert "genai_span_name_format" in command_with_base_name["ids"]


def test_an_empty_attribute_does_not_select_a_template(
    refinement_advice: list[dict[str, set[str]]],
) -> None:
    empty_model = refinement_advice[5]
    assert "genai_span_name_format" not in empty_model["ids"]


def test_a_provider_refinement_sets_the_expected_attributes(
    refinement_advice: list[dict[str, set[str]]],
) -> None:
    _, _, anthropic, openai, *_ = refinement_advice
    assert "openai.api.type" in openai["missing"]
    assert "openai.api.type" not in anthropic["missing"]


# Span types and operation names from semantic-conventions-genai#877 and #878.
@pytest.fixture(scope="module")
def renamed_advice(
    tmp_path_factory: pytest.TempPathFactory,
) -> dict[str, list[dict[str, Any]]]:
    check_weaver()
    model = {
        "spans": {
            "gen_ai.client.response.fetch": {
                "kind": "client",
                "attributes": {"gen_ai.response.id": "recommended"},
            },
            "gen_ai.tool.call": {
                "kind": "internal",
                "attributes": {"gen_ai.tool.call.id": "recommended"},
            },
            "gen_ai.client.embedding": {
                "kind": "client",
                "attributes": {"gen_ai.response.model": "recommended"},
            },
            "gen_ai.agent.invocation": {
                "kind": "internal",
                "attributes": {
                    "gen_ai.usage.input_tokens": "recommended_conditional",
                },
            },
        },
        "enums": {
            "gen_ai.operation.name": [
                "fetch_response",
                "call_tool",
                "embed",
                "invoke_agent",
                "invoke_workflow",
            ]
        },
    }
    report = _live_check(
        tmp_path_factory.mktemp("genai-policy-renamed"),
        DOMAIN.registry,
        model,
        [
            _operation_span("fetch_response", "client", "fetch_response"),
            _operation_span("call_tool", "internal", "call_tool"),
            _operation_span("call_tool remote", "client", "call_tool"),
            _operation_span("embed", "client", "embed"),
            _operation_span("invoke_agent", "internal", "invoke_agent"),
            _operation_span("invoke_workflow", "internal", "invoke_workflow"),
            _operation_span("invoke_workflow remote", "client", "invoke_workflow"),
        ],
    )
    return {
        span["name"]: span["live_check_result"]["all_advice"]
        for sample in report["samples"]
        if (span := sample.get("span")) is not None
    }


@pytest.mark.parametrize(
    ("span_name", "expected"),
    [
        ("fetch_response", {"gen_ai.response.id"}),
        ("call_tool", {"gen_ai.tool.call.id"}),
        ("embed", {"gen_ai.response.model"}),
        ("invoke_agent", {"gen_ai.usage.input_tokens"}),
        ("invoke_workflow", set()),
    ],
)
def test_renamed_span_types_are_checked_for_expected_attributes(
    renamed_advice: dict[str, list[dict[str, Any]]],
    span_name: str,
    expected: set[str],
) -> None:
    assert {
        advice["context"]["missing_attribute"]
        for advice in renamed_advice[span_name]
        if advice["id"] == "genai_expected_attribute_missing"
    } == expected


@pytest.mark.parametrize(
    ("span_name", "unexpected"),
    [
        ("call_tool", False),
        ("call_tool remote", True),
        ("invoke_workflow", False),
        ("invoke_workflow remote", True),
    ],
)
def test_renamed_span_types_pin_the_span_kind(
    renamed_advice: dict[str, list[dict[str, Any]]],
    span_name: str,
    unexpected: bool,
) -> None:
    ids = {advice["id"] for advice in renamed_advice[span_name]}
    assert ("genai_span_kind_unexpected" in ids) is unexpected
