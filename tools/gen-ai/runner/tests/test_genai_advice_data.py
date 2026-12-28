# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Staging the content schemas weaver's policies read."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from threading import Barrier

import pytest

import genai_conformance
from genai_conformance import DOMAIN, _advice_data

SCHEMA = json.dumps(
    {"$ref": "http://json-schema.org/draft-07/schema#"}, indent=2
)


@pytest.fixture(name="registry")
def _registry(tmp_path, monkeypatch) -> Path:
    monkeypatch.setenv("SEMCONV_CACHE", str(tmp_path / "cache"))
    schemas = tmp_path / "model" / "gen-ai"
    schemas.mkdir(parents=True)
    (schemas / "gen-ai-tool-definitions.json").write_text(SCHEMA)
    return tmp_path / "model"


def test_the_unfetchable_ref_is_rewritten_in_the_staged_copy(
    registry,
) -> None:
    staged = Path(_advice_data(registry)).parent

    schema = (staged / "gen-ai-tool-definitions.json").read_text()
    assert json.loads(schema) == {"type": "object"}


def test_the_registry_is_left_alone(registry) -> None:
    _advice_data(registry)

    source = registry / "gen-ai" / "gen-ai-tool-definitions.json"
    assert source.read_text() == SCHEMA


def test_staging_again_leaves_what_an_earlier_run_reads(registry) -> None:
    """Two runs can share a cache, and weaver reads its copy all along."""
    first = Path(_advice_data(registry)).parent
    before = {path.name: path.read_text() for path in first.iterdir()}
    (registry / "gen-ai" / "gen-ai-tool-definitions.json").write_text("{}")

    second = Path(_advice_data(registry)).parent

    assert second != first
    assert before == {path.name: path.read_text() for path in first.iterdir()}


def test_only_the_same_pin_and_model_reuse_advice(registry, monkeypatch):
    domain = replace(DOMAIN)
    monkeypatch.setattr(type(domain), "registry", property(lambda _: registry))
    model = registry / "model.json"
    model.write_text('{"spans": {}}')
    first = domain.weaver_defaults(model_path=model).advice_data
    assert first is not None
    staged = Path(first).parent
    original = staged / "coverage-model.json"
    before = original.stat().st_mtime_ns
    assert domain.weaver_defaults(model_path=model).advice_data == first
    assert original.stat().st_mtime_ns == before
    assert _advice_data(registry, model, registry_pin="other") != first
    assert domain.weaver_defaults(registry, model).advice_data != first

    model.write_text('{"spans": {}, "metrics": {}}')
    assert domain.weaver_defaults(model_path=model).advice_data != first
    assert original.read_text() == '{"spans": {}}'


def test_concurrent_publishers_reuse_one_complete_directory(
    registry, monkeypatch
):
    model = registry / "model.json"
    model.write_text('{"spans": {}}')
    barrier = Barrier(2)
    domain = replace(DOMAIN)
    monkeypatch.setattr(type(domain), "registry", property(lambda _: registry))
    write = genai_conformance.write_span_types

    staging = []

    def together(source, output):
        # Both runners must be staging before either can publish.
        staging.append(source.parent)
        barrier.wait(timeout=10)
        write(source, output)

    monkeypatch.setattr(genai_conformance, "write_span_types", together)
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [
            pool.submit(domain.weaver_defaults, model_path=model)
            for _ in range(2)
        ]
        first, second = [future.result().advice_data for future in futures]

    assert first == second
    assert len(set(staging)) == 2
    directory = Path(first).parent
    assert sorted(p.name for p in directory.iterdir()) == [
        "coverage-model.json",
        "gen-ai-tool-definitions.json",
        "span-types.json",
    ]
    assert json.loads((directory / "coverage-model.json").read_text()) == {
        "spans": {}
    }
    assert json.loads((directory / "span-types.json").read_text()) == {
        "operations": {},
        "protocols": {},
    }
    assert json.loads(
        (directory / "gen-ai-tool-definitions.json").read_text()
    ) == {"type": "object"}
    assert list(directory.parent.iterdir()) == [directory]


def test_failed_staging_leaves_no_partial_cache(registry, monkeypatch):
    model = registry / "model.json"
    model.write_text('{"spans": {}}')

    def fail(*args):
        raise OSError("interrupted")

    with monkeypatch.context() as patch:
        patch.setattr(genai_conformance, "write_span_types", fail)
        with pytest.raises(OSError, match="interrupted"):
            _advice_data(registry, model, registry_pin="same")

    staged = Path(_advice_data(registry, model, registry_pin="same")).parent
    assert (staged / "gen-ai-tool-definitions.json").is_file()
    assert list(staged.parent.iterdir()) == [staged]


def test_partial_schema_set_cannot_mask_a_complete_checkout(registry):
    model = registry / "model.json"
    model.write_text('{"spans": {}}')

    def stage():
        return Path(_advice_data(registry, model, registry_pin="same")).parent

    partial = stage()
    extra = registry / "gen-ai" / "extra.json"
    extra.write_text('{"type": "string"}')
    complete = stage()
    assert (complete / extra.name).read_text() == extra.read_text()
    assert not (partial / extra.name).exists()

    extra.write_text('{"type": "number"}')
    assert (stage() / extra.name).read_text() == extra.read_text()
    assert (complete / extra.name).read_text() == '{"type": "string"}'
