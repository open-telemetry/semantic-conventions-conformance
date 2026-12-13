# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""DynamoDB's AWS-specific span naming rule."""

import json
import subprocess
from pathlib import Path

import opentelemetry.conformance
from database_conformance import DOMAIN
from opentelemetry.conformance import check_weaver


def test_dynamodb_span_names(tmp_path: Path) -> None:
    check_weaver()
    root = Path(__file__).resolve().parents[4]
    policy = root / "scenarios/database/contracts/dynamodb-aws-sdk-v2.rego"
    common = Path(opentelemetry.conformance.__file__).parent / "policies"
    samples = []
    for name, service, kind in [
        ("DynamoDb.GetItem", "DynamoDb", "client"),
        ("DynamoDB.GetItem", "DynamoDb", "client"),
        ("Other.GetItem", "Other", "client"),
        ("DynamoDb.PutItem", "DynamoDb", "server"),
    ]:
        samples.append(
            {
                "span": {
                    "name": name,
                    "kind": kind,
                    "attributes": [
                        {"name": "rpc.system", "value": "aws-api"},
                        {"name": "rpc.service", "value": service},
                        {"name": "rpc.method", "value": name.split(".")[1]},
                    ],
                }
            }
        )
    input_path = tmp_path / "input.json"
    report_dir = tmp_path / "report"
    input_path.write_text(json.dumps(samples), encoding="utf-8")
    result = subprocess.run(
        [
            "weaver",
            "registry",
            "live-check",
            "--quiet",
            "--registry",
            str(DOMAIN.registry),
            "--input-source",
            str(input_path),
            "--advice-policies",
            str(common),
            "--advice-policies",
            str(policy),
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
    report = json.loads(
        (report_dir / "live_check.json").read_text(encoding="utf-8")
    )
    findings = {
        (span["name"], span["kind"]): {
            entry["id"] for entry in span["live_check_result"]["all_advice"]
        }
        for sample in report["samples"]
        if (span := sample.get("span")) is not None
    }
    assert (
        "dynamodb_span_name_format" in findings[("DynamoDb.GetItem", "client")]
    )
    for key in [
        ("DynamoDB.GetItem", "client"),
        ("Other.GetItem", "client"),
        ("DynamoDb.PutItem", "server"),
    ]:
        assert "dynamodb_span_name_format" not in findings[key]
