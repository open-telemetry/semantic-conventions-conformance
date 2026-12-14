# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
INSTALLER = ".github/scripts/install-weaver.sh"


@pytest.mark.parametrize(
    ("workflow", "job", "step_name"),
    [
        ("runner-checks.yml", "test", "Install weaver on Linux"),
        ("runner-scenarios.yml", "scenarios", "Install weaver"),
        ("report.yml", "build", "Install weaver"),
    ],
)
def test_workflow_uses_shared_installer(
    workflow: str, job: str, step_name: str
) -> None:
    data = yaml.safe_load(
        (REPO / ".github" / "workflows" / workflow).read_text(encoding="utf-8")
    )
    steps = data["jobs"][job]["steps"]
    install_index = next(i for i, step in enumerate(steps) if step["name"] == step_name)
    checkout_index = next(
        i for i, step in enumerate(steps) if step["name"] == "Checkout repository"
    )
    install = steps[install_index]
    assert checkout_index < install_index
    assert install["run"] == f"bash {INSTALLER}"
    assert install["env"]["GH_TOKEN"] == "${{ github.token }}"
    if workflow == "runner-checks.yml":
        assert install["if"] == "runner.os == 'Linux'"


@pytest.mark.skipif(sys.platform == "win32", reason="Installer runs on Linux")
@pytest.mark.parametrize("failure", ["", "curl", "gh"])
def test_installer_verifies_before_extracting(tmp_path: Path, failure: str) -> None:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = tmp_path / "commands"
    for command in ("curl", "gh", "sudo", "weaver"):
        stub = bin_dir / command
        stub.write_text(
            "#!/bin/bash\n"
            f'printf "%s\\n" "{command} $*" >> "$COMMAND_LOG"\n'
            f'if [ "$FAIL_COMMAND" = "{command}" ]; then exit 1; fi\n',
            encoding="utf-8",
        )
        stub.chmod(0o755)
    result = subprocess.run(
        ["bash", INSTALLER],
        cwd=REPO,
        env={
            **os.environ,
            "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
            "RUNNER_TEMP": str(tmp_path),
            "COMMAND_LOG": str(log),
            "FAIL_COMMAND": failure,
        },
        capture_output=True,
        text=True,
        check=False,
    )
    commands = log.read_text(encoding="utf-8").splitlines()
    version = next(
        line.split("=", 1)[1]
        for line in (REPO / "tools/runner/src/opentelemetry/conformance/versions.env")
        .read_text(encoding="utf-8")
        .splitlines()
        if line.startswith("WEAVER_VERSION=")
    )
    archive = tmp_path / "weaver.tar.xz"
    assert commands[0] == (
        "curl -fsSL https://github.com/open-telemetry/weaver/releases/download/"
        f"{version}/weaver-x86_64-unknown-linux-gnu.tar.xz -o {archive}"
    )
    if failure == "curl":
        assert result.returncode != 0
        assert len(commands) == 1
        return
    assert commands[1] == f"gh attestation verify {archive} --repo open-telemetry/weaver"
    if failure == "gh":
        assert result.returncode != 0
        assert len(commands) == 2
        return
    assert result.returncode == 0, result.stderr
    assert commands[2:] == [
        f"sudo tar -xJf {archive} -C /usr/local/bin --strip-components=1 --wildcards */weaver",
        "weaver --version",
    ]
