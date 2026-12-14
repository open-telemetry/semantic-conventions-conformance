# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""DynamoDB's AWS-specific span naming rule."""

import json
import subprocess
import sys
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
    legacy = {"rpc.system": "aws-api", "rpc.service": "DynamoDb"}
    stable = {"db.system.name": "aws.dynamodb"}
    for name, kind, attributes in [
        ("DynamoDb.GetItem", "client", legacy),
        ("DynamoDB.GetItem", "client", legacy),
        ("DynamoDb.PutItem", "client", stable),
        ("DynamoDB.PutItem", "client", stable),
        ("Other.GetItem", "client", {"rpc.system": "aws-api", "rpc.service": "Other"}),
        ("DynamoDb.PutItem", "server", stable),
    ]:
        samples.append(
            {
                "span": {
                    "name": name,
                    "kind": kind,
                    "attributes": [
                        {"name": "rpc.method", "value": name.split(".")[1]},
                        *(
                            {"name": key, "value": value}
                            for key, value in attributes.items()
                        ),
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
        creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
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
    assert (
        "dynamodb_span_name_format" in findings[("DynamoDb.PutItem", "client")]
    )
    for key in [
        ("DynamoDB.GetItem", "client"),
        ("DynamoDB.PutItem", "client"),
        ("Other.GetItem", "client"),
        ("DynamoDb.PutItem", "server"),
    ]:
        assert "dynamodb_span_name_format" not in findings[key]
