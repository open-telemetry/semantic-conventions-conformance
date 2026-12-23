# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""GenAI content validation policy: encoding and producer-side shape checks."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from genai_conformance import DOMAIN
from opentelemetry.conformance import check_weaver, coverage_model_for

_CONTENT_IDS = {
    "genai_content_schema",
    "genai_content_json_string",
    "genai_content_missing_parts",
    "genai_content_part_type",
    "genai_content_text_part",
}


def _span(name: str, attr_name: str, value: Any) -> dict[str, Any]:
    return {
        "span": {
            "name": name,
            "kind": "client",
            "attributes": [
                {"name": "gen_ai.operation.name", "value": "chat"},
                {"name": attr_name, "value": value},
            ],
        }
    }


def _run_content_policy(
    root: Path,
    registry: Path,
    policies: tuple[str, ...],
    advice_data: str,
    samples: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    input_path = root / "input.json"
    report_dir = root / "report"
    input_path.write_text(json.dumps(samples), encoding="utf-8")

    cmd = [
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
        "--advice-data",
        advice_data,
        "--format",
        "json",
        "--fail-on",
        "none",
        "--no-stream",
        "--output",
        str(report_dir),
    ]
    for policy in policies:
        cmd.extend(["--advice-policies", policy])

    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stderr

    report = json.loads(
        (report_dir / "live_check.json").read_text(encoding="utf-8")
    )
    out: dict[str, list[dict[str, Any]]] = {}
    for sample in report["samples"]:
        span = sample.get("span")
        if span is None:
            continue
        out[span["name"]] = [
            advice
            for attr in span.get("attributes", [])
            for advice in attr.get("live_check_result", {}).get(
                "all_advice", []
            )
            if advice["id"] in _CONTENT_IDS
        ]
    return out


@pytest.fixture(scope="module")
def content_advice(
    tmp_path_factory: pytest.TempPathFactory,
) -> dict[str, list[dict[str, Any]]]:
    check_weaver()
    registry = DOMAIN.registry
    model_path = coverage_model_for(registry, pin=DOMAIN._pin)
    defaults = DOMAIN.weaver_defaults(registry, model_path)
    assert defaults.advice_data is not None

    valid_messages = [
        {"role": "user", "parts": [{"type": "text", "content": "hi"}]}
    ]
    samples = [
        _span("structured-valid", "gen_ai.input.messages", valid_messages),
        _span(
            "json-string-valid",
            "gen_ai.input.messages",
            json.dumps(valid_messages),
        ),
        _span(
            "json-string-inner-issues",
            "gen_ai.input.messages",
            json.dumps(
                [
                    {"role": "user", "content": "raw"},
                    {
                        "role": "user",
                        "parts": [
                            {"type": "text", "text": "hi"},
                            {
                                "type": "image_url",
                                "image_url": {"url": "https://example.com/a"},
                            },
                        ],
                    },
                ]
            ),
        ),
        _span(
            "json-string-schema-error",
            "gen_ai.input.messages",
            json.dumps({"not": "an-array"}),
        ),
        _span("non-json-string", "gen_ai.system_instructions", "Be concise."),
        _span(
            "missing-parts-output",
            "gen_ai.output.messages",
            [{"role": "assistant", "content": "hello"}],
        ),
        _span(
            "missing-parts-tool-calls",
            "gen_ai.output.messages",
            [
                {
                    "role": "assistant",
                    "tool_calls": [
                        {
                            "id": "call_1",
                            "type": "function",
                            "function": {
                                "name": "get_weather",
                                "arguments": "{}",
                            },
                        }
                    ],
                }
            ],
        ),
        _span(
            "redacted-message-input",
            "gen_ai.input.messages",
            [{"role": "user"}],
        ),
        _span(
            "redacted-message-output",
            "gen_ai.output.messages",
            [{"role": "assistant", "finish_reason": "stop"}],
        ),
        _span(
            "other-part-default",
            "gen_ai.input.messages",
            [
                {
                    "role": "user",
                    "parts": [
                        {"type": "_OTHER", "type_original": "custom_block"}
                    ],
                }
            ],
        ),
        _span(
            "unmapped-parts",
            "gen_ai.input.messages",
            [
                {
                    "role": "user",
                    "parts": [
                        {"type": "image_url"},
                        {"type": "input_audio"},
                        {"type": "anthropic_image"},
                        {"type": ".leading_dot"},
                        {"type": "trailing_dot."},
                    ],
                }
            ],
        ),
        _span(
            "provider-prefixed",
            "gen_ai.input.messages",
            [
                {
                    "role": "user",
                    "parts": [
                        {
                            "type": "anthropic.search_result",
                            "content": [{"type": "text", "text": "nested"}],
                        },
                        {"type": "gcp.vertex_ai.thought_signature"},
                    ],
                }
            ],
        ),
        _span(
            "text-part-raw",
            "gen_ai.input.messages",
            [{"role": "user", "parts": [{"type": "text", "text": "hi"}]}],
        ),
        _span(
            "text-part-redacted",
            "gen_ai.input.messages",
            [{"role": "user", "parts": [{"type": "text"}]}],
        ),
        _span(
            "system-unknown-part",
            "gen_ai.system_instructions",
            [{"type": "image_url"}],
        ),
        _span(
            "system-valid",
            "gen_ai.system_instructions",
            [{"type": "text", "content": "Be concise."}],
        ),
        _span("null-value", "gen_ai.input.messages", None),
    ]
    return _run_content_policy(
        tmp_path_factory.mktemp("genai-content-policy"),
        registry,
        defaults.policies,
        defaults.advice_data,
        samples,
    )


def _ids(advice: list[dict[str, Any]]) -> set[str]:
    return {entry["id"] for entry in advice}


def test_structured_valid_content_passes(
    content_advice: dict[str, list[dict[str, Any]]],
) -> None:
    assert content_advice["structured-valid"] == []
    assert content_advice["system-valid"] == []
    assert content_advice["null-value"] == []


def test_json_string_is_flagged_and_still_checked_inside(
    content_advice: dict[str, list[dict[str, Any]]],
) -> None:
    (finding,) = content_advice["json-string-valid"]
    assert finding["id"] == "genai_content_json_string"
    assert finding["level"] == "violation"
    assert finding["context"] == {"attribute": "gen_ai.input.messages"}
    assert finding["message"] == (
        "Attribute 'gen_ai.input.messages' is a JSON-encoded string; "
        "emit a structured AnyValue instead."
    )

    assert _ids(content_advice["json-string-inner-issues"]) == {
        "genai_content_json_string",
        "genai_content_missing_parts",
        "genai_content_part_type",
        "genai_content_text_part",
    }
    assert _ids(content_advice["json-string-schema-error"]) == {
        "genai_content_json_string",
        "genai_content_schema",
    }


def test_non_json_string_reports_only_schema_violation(
    content_advice: dict[str, list[dict[str, Any]]],
) -> None:
    assert _ids(content_advice["non-json-string"]) == {"genai_content_schema"}


def test_message_without_parts_is_flagged_only_when_unmapped_content_present(
    content_advice: dict[str, list[dict[str, Any]]],
) -> None:
    (finding,) = content_advice["missing-parts-output"]
    assert finding["id"] == "genai_content_missing_parts"
    assert finding["context"] == {"attribute": "gen_ai.output.messages"}

    (tool_finding,) = content_advice["missing-parts-tool-calls"]
    assert tool_finding["id"] == "genai_content_missing_parts"
    assert tool_finding["context"] == {"attribute": "gen_ai.output.messages"}

    assert content_advice["redacted-message-input"] == []
    assert content_advice["redacted-message-output"] == []


def test_unmapped_part_types_are_flagged_and_prefixed_pass(
    content_advice: dict[str, list[dict[str, Any]]],
) -> None:
    flagged = {
        entry["context"]["part_type"]
        for entry in content_advice["unmapped-parts"]
        if entry["id"] == "genai_content_part_type"
    }
    assert flagged == {
        "image_url",
        "input_audio",
        "anthropic_image",
        ".leading_dot",
        "trailing_dot.",
    }
    assert content_advice["provider-prefixed"] == []
    assert content_advice["other-part-default"] == []

    (sys_finding,) = content_advice["system-unknown-part"]
    assert sys_finding["id"] == "genai_content_part_type"
    assert sys_finding["context"] == {
        "attribute": "gen_ai.system_instructions",
        "part_type": "image_url",
    }


def test_text_part_with_text_field_is_flagged_but_redacted_passes(
    content_advice: dict[str, list[dict[str, Any]]],
) -> None:
    assert _ids(content_advice["text-part-raw"]) == {"genai_content_text_part"}
    assert content_advice["text-part-redacted"] == []


def test_known_part_types_follow_the_loaded_schema(tmp_path: Path) -> None:
    """Removing ``_OTHER`` from ``GenericPart.not.enum`` flags it."""
    check_weaver()
    registry = DOMAIN.registry
    model_path = coverage_model_for(registry, pin=DOMAIN._pin)
    defaults = DOMAIN.weaver_defaults(registry, model_path)
    assert defaults.advice_data is not None

    staged = tmp_path / "data"
    shutil.copytree(Path(defaults.advice_data).parent, staged)
    schema_path = staged / "gen-ai-input-messages.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    known = schema["$defs"]["GenericPart"]["properties"]["type"]["not"]["enum"]
    known.remove("_OTHER")
    schema_path.write_text(json.dumps(schema), encoding="utf-8")

    advice = _run_content_policy(
        tmp_path,
        registry,
        defaults.policies,
        str(staged / "*.json"),
        [
            _span(
                "other-part",
                "gen_ai.input.messages",
                [
                    {
                        "role": "user",
                        "parts": [
                            {"type": "_OTHER", "type_original": "custom_block"}
                        ],
                    }
                ],
            )
        ],
    )
    assert _ids(advice["other-part"]) == {"genai_content_part_type"}
