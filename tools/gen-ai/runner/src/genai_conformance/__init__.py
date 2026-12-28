# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance runs against the GenAI semantic conventions.

The whole domain: the ``semantic-conventions-genai`` registry at a pinned SHA,
the advice policies that check it, and how to recognise a GenAI span.
Everything a directory declaring ``runner: genai-conformance`` then gets is
the runner's :class:`~.Domain`.

The mock LLM server is not part of it: a directory declares the one it talks
to under ``server:``.
"""

import atexit
import hashlib
import json
import shutil
import tempfile
from pathlib import Path

from opentelemetry.conformance import (
    Domain,
    cache_dir,
    require_pin,
    resolve_coverage_model,
)

from ._coverage import classifier, span_types

_HERE = Path(__file__).parent

_UNFETCHABLE_REF = '"$ref": "http://json-schema.org/draft-07/schema#"'


def _advice_data(
    registry: Path,
    model_path: Path | None = None,
    *,
    registry_pin: str | None = None,
) -> str:
    """A ``--advice-data`` glob of the GenAI content JSON schemas.

    The schemas are copied out of the registry before being handed to weaver,
    because gen-ai-tool-definitions.json references the external draft-07
    meta-schema, which weaver's rego engine refuses to fetch at eval time, and
    the $ref has to be rewritten to a local object. The registry may be
    somebody's working tree, which is not ours to edit — so the rewrite
    happens on the copy. Only immutable pins can share the staged files.
    """
    # Hash and stage the same snapshot. A concurrent checkout refresh can
    # otherwise leave a partial set cached under the right registry pin.
    schemas = {
        path.name: path.read_text(encoding="utf-8")
        for path in sorted((registry / "gen-ai").glob("*.json"))
    }
    model = model_path.read_bytes() if model_path is not None else None
    if registry_pin is None or model is None:
        staged = Path(tempfile.mkdtemp(prefix="otel-conformance-advice-"))
        atexit.register(shutil.rmtree, staged, ignore_errors=True)
        _stage(registry, model, schemas, staged)
    else:
        key = hashlib.sha256(registry_pin.encode())
        for source in (
            model,
            Path(__file__).read_bytes(),
            (_HERE / "_coverage.py").read_bytes(),
        ):
            key.update(hashlib.sha256(source).digest())
        for name, text in schemas.items():
            key.update(name.encode() + b"\0")
            key.update(hashlib.sha256(text.encode()).digest())
        root = cache_dir() / "advice-data" / "genai-pinned"
        staged = root / key.hexdigest()
        if not staged.is_dir():
            root.mkdir(parents=True, exist_ok=True)
            # Publish only a complete set. Another runner can win the
            # rename and start reading its identical copy immediately.
            with tempfile.TemporaryDirectory(dir=root) as tmp:
                _stage(registry, model, schemas, Path(tmp))
                try:
                    Path(tmp).rename(staged)
                except OSError:
                    if not staged.is_dir():
                        raise
    return str(staged / "*.json")


def _stage(
    registry: Path,
    model: bytes | None,
    schemas: dict[str, str],
    staged: Path,
) -> None:
    coverage = staged / "coverage-model.json"
    if model is None:
        resolve_coverage_model(registry, coverage)
    else:
        coverage.write_bytes(model)

    write_span_types(coverage, staged / "span-types.json")
    for name, text in schemas.items():
        (staged / name).write_text(
            text.replace(_UNFETCHABLE_REF, '"type": "object"'),
            encoding="utf-8",
        )


def write_span_types(model_path: Path, output: Path) -> None:
    """Stage the span types the policies match spans to, for this model."""
    model = json.loads(model_path.read_text(encoding="utf-8"))
    output.write_text(
        json.dumps(span_types(model).policy, indent=2), encoding="utf-8"
    )


DOMAIN = Domain(
    name="genai-conformance",
    repo="open-telemetry/semantic-conventions-genai",
    ref=require_pin(_HERE / "versions.env", "SEMCONV_GENAI_REF"),
    classifier=classifier,
    policies=_HERE / "policies",
    advice_data=_advice_data,
)

# Named in pyproject.toml: the runner entry point and the console script.
genai_session = DOMAIN.session
cli = DOMAIN.cli

__all__ = ["DOMAIN", "cli", "genai_session"]
