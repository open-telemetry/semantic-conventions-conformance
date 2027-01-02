# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Parsing ``conformance.yaml``.

A misparse silently weakens a check, so the cases that matter are the ones
where an invalid file must raise rather than be tolerated.
"""

from __future__ import annotations

from pathlib import Path
from textwrap import indent

import pytest

from opentelemetry.conformance import (
    PackageSpec,
    ServerSpec,
    SpanMatch,
    SpecError,
    WeaverSpec,
    load_spec,
    scenarios,
)

MINIMAL = """
instrumented_library: demo
instrumentation_library: demo-instrumentation
scenarios:
  inference:
    run: python inference.py
"""


def write(tmp_path: Path, document: str) -> Path:
    (tmp_path / "conformance.yaml").write_text(document)
    return tmp_path


def test_minimal_spec_leaves_signal_expectations_unchecked(
    tmp_path: Path,
) -> None:
    spec = load_spec(write(tmp_path, MINIMAL))

    assert spec.instrumented_library == "demo"
    assert spec.instrumentation_library == "demo-instrumentation"
    assert spec.otlp_protocol == "grpc"
    scenario = spec.scenarios["inference"]
    assert scenario.run == ("python", "inference.py")
    assert scenario.spans is None
    assert scenario.metrics is None
    assert scenario.events is None
    assert scenario.expected_violations == ()


def test_instrumentation_scope_exact_match_is_scoped_to_signal(
    tmp_path: Path,
) -> None:
    spec = load_spec(
        write(
            tmp_path,
            """
instrumented_library: demo
instrumentation_library: demo-instrumentation
scenarios:
  inference:
    run: python inference.py
    spans:
      - match:
          attributes: {operation: chat}
        expect:
          count: 1
          instrumentation_scope:
            name: demo.instrumentation
            version: 1.2.3
            schema_url: {present: true}
""",
        )
    )

    scope = spec.scenarios["inference"].spans[0].instrumentation_scope
    assert scope is not None
    assert scope.name is not None
    assert scope.name.equals == "demo.instrumentation"
    assert scope.version is not None
    assert scope.version.equals == "1.2.3"
    assert scope.schema_url is not None
    assert scope.schema_url.present is True


@pytest.mark.parametrize(
    ("scope", "message"),
    [
        ("{}", "declare at least one field"),
        ("name: null", "non-empty string or a presence matcher"),
        ("name: demo\nunknown: value", "unknown key"),
        ("name: demo\nversion: ''", "non-empty string"),
        ("name: demo\nversion: {distinct: 2}", "unknown key"),
        (
            "name: demo\nschema_url: {present: 1}",
            "present must be a boolean",
        ),
    ],
)
def test_instrumentation_scope_is_strict(
    tmp_path: Path, scope: str, message: str
) -> None:
    with pytest.raises(SpecError, match=message):
        load_spec(
            write(
                tmp_path,
                """
instrumented_library: demo
instrumentation_library: demo-instrumentation
scenarios:
  inference:
    run: python inference.py
    spans:
      - match:
          attributes: {operation: chat}
        expect:
          count: 1
          instrumentation_scope:
"""
                + indent(scope, "            ")
                + "\n",
            )
        )


def test_runner_config_is_available_to_the_selected_runner(
    tmp_path: Path,
) -> None:
    spec = load_spec(
        write(
            tmp_path,
            MINIMAL
            + """
runner_config:
  backend: postgresql
""",
        )
    )

    assert spec.runner_config == {"backend": "postgresql"}


def test_runner_config_must_be_a_mapping(tmp_path: Path) -> None:
    with pytest.raises(SpecError, match=r"conformance.yaml.runner_config"):
        load_spec(
            write(
                tmp_path,
                MINIMAL
                + """
runner_config: postgresql
""",
            )
        )


def test_declared_but_empty_is_checked_exactly(tmp_path: Path) -> None:
    spec = load_spec(
        write(
            tmp_path,
            MINIMAL
            + """
    spans: []
    metrics: []
    events: []
""",
        )
    )

    scenario = spec.scenarios["inference"]
    assert scenario.spans == ()
    assert scenario.metrics == ()
    assert scenario.events == ()


def test_scenarios_keeps_declaration_order(tmp_path: Path) -> None:
    directory = write(
        tmp_path,
        """
instrumented_library: demo
instrumentation_library: demo-instrumentation
scenarios:
  zebra:
    run: python zebra.py
  alpha:
    run: python alpha.py
""",
    )

    assert scenarios(directory) == ["zebra", "alpha"]


def test_scenario_contract_supplies_shared_expectations(
    tmp_path: Path,
) -> None:
    (tmp_path / "client.yaml").write_text(
        """
scenarios:
  client:
    spans:
      - match:
          attributes:
            http.request.method: GET
        expect:
          count: 4
    events: []
"""
    )
    spec = load_spec(
        write(
            tmp_path,
            """
instrumented_library: demo
instrumentation_library: demo-instrumentation
scenario_contract: client.yaml
scenarios:
  client:
    run: python client.py
""",
        )
    )

    scenario = spec.scenarios["client"]
    assert scenario.run == ("python", "client.py")
    assert scenario.spans is not None
    assert scenario.spans[0].count == 4
    assert scenario.events == ()


def test_scenario_list_contract_generates_one_scenario_per_entry(
    tmp_path: Path,
) -> None:
    (tmp_path / "client.yaml").write_text(
        """
description: Shared HTTP requests.
owner: http
scenarios:
  - description: The same description may repeat.
    action: {request: {method: GET, path: /one}}
    expect:
      spans:
        - match:
            attributes: {url.full: "${SERVER}/one"}
          expect: {count: 1}
  - description: The same description may repeat.
    action: {request: {method: GET, path: /two}}
    expect: {events: []}
"""
    )
    spec = load_spec(
        write(
            tmp_path,
            """
instrumented_library: demo
instrumentation_library: demo-instrumentation
scenario_contract: client.yaml
scenario_run: python client.py
""",
        )
    )

    assert list(spec.scenarios) == ["0000", "0001"]
    first, second = spec.scenarios.values()
    assert first.description == second.description
    assert first.index == 0
    assert second.index == 1
    assert first.action == {"request": {"method": "GET", "path": "/one"}}
    assert second.action == {"request": {"method": "GET", "path": "/two"}}
    assert first.run == second.run == ("python", "client.py")
    assert first.spans is not None
    assert first.spans[0].match.attributes == {"url.full": "${SERVER}/one"}
    assert second.events == ()


def test_indexed_contract_overrides_only_expectations(tmp_path: Path) -> None:
    (tmp_path / "client.yaml").write_text(
        """
scenarios:
  - description: First
    action: {kind: query, sql: SELECT 1}
    expect: {metrics: [duration], events: []}
  - description: Second
    action: {kind: query, sql: SELECT 2}
    expect: {metrics: [duration]}
"""
    )
    spec = load_spec(
        write(
            tmp_path,
            """
instrumented_library: demo
instrumentation_library: demo-instrumentation
scenario_contract: client.yaml
scenario_run: run
scenarios:
  "0000": {metrics: null}
""",
        )
    )
    first, second = spec.scenarios.values()
    assert first.action == {"kind": "query", "sql": "SELECT 1"}
    assert first.metrics is None
    assert first.events == ()
    assert second.action == {"kind": "query", "sql": "SELECT 2"}
    assert second.metrics == ("duration",)


THREE_ENTRIES = """
scenarios:
  - description: Runs a query.
    action: {kind: query}
    expect: {metrics: [duration]}
  - description: Calls a procedure.
    action: {kind: call}
    expect: {metrics: [duration]}
  - description: Runs a batch.
    action: {kind: batch}
    expect: {metrics: [duration]}
"""


def indexed(tmp_path: Path, scenarios: str) -> PackageSpec:
    (tmp_path / "client.yaml").write_text(THREE_ENTRIES)
    return load_spec(
        write(
            tmp_path,
            f"""
instrumented_library: demo
instrumentation_library: demo-instrumentation
scenario_contract: client.yaml
scenario_run: run
env: {{MODE: package, KEPT: package}}
scenarios: {scenarios}
""",
        )
    )


def test_a_package_sets_env_and_skips_by_ordinal(tmp_path: Path) -> None:
    spec = indexed(
        tmp_path,
        '{"0000": {env: {MODE: direct}}, "0001": {skip: No procedure API.}}',
    )

    query, call, batch = spec.scenarios.values()
    assert query.env == {"MODE": "direct"}
    assert query.metrics == ("duration",)
    assert call.skip == "No procedure API."
    assert call.display_name == "[1] Calls a procedure."
    assert (query.skip, batch.skip, batch.env) == (None, None, {})


@pytest.mark.parametrize(
    ("scenarios", "message"),
    [
        ('{"0001": {skip: true}}', "skip: expected a non-empty string"),
        ('{"0001": {skip: ""}}', "skip: expected a non-empty string"),
        ('{"0001": {skip: null}}', "skip is required"),
        ('{"0003": {skip: Gone.}}', r"unknown: \['0003'\]"),
        (
            '{"0001": {skip: No API., env: {MODE: x}, metrics: []}}',
            r"\['env', 'metrics'\] would have no effect",
        ),
        ('{"0001": {env: {MODE: 1}}}', "must be strings"),
        (
            '{"0000": {skip: a}, "0001": {skip: b}, "0002": {skip: c}}',
            "skips every scenario",
        ),
    ],
)
def test_an_invalid_env_or_skip_is_rejected(
    tmp_path: Path, scenarios: str, message: str
) -> None:
    with pytest.raises(SpecError, match=message):
        indexed(tmp_path, scenarios)


def test_only_an_indexed_contract_has_skips(tmp_path: Path) -> None:
    """A package that lists its own scenarios leaves one out instead."""
    with pytest.raises(SpecError, match="unknown key"):
        load_spec(write(tmp_path, MINIMAL + "    skip: No API.\n"))


@pytest.mark.parametrize(
    ("expect", "valid", "message"),
    [
        ("semantic_conventions: {db.namespace: {if_present: FREE}}", True, ""),
        ("count: 1\nsemantic_conventions: {db.namespace: FREE}", True, ""),
        ("count: null\nsemantic_conventions: {db.namespace: FREE}", False, "integer"),
        ("count: true\nsemantic_conventions: {db.namespace: FREE}", False, "integer"),
        ("count: false\nsemantic_conventions: {db.namespace: FREE}", False, "integer"),
        ("attributes: {db.query.text: {present: true}}\nsemantic_conventions: {db.namespace: FREE}", False, "hard assertions"),
        ("instrumentation_scope: {name: demo}\nsemantic_conventions: {db.namespace: FREE}", False, "hard assertions"),
        ("attributes: {db.query.text: {present: true}}", False, "integer"),
    ],
)
def test_semantic_only_span_optional_count(
    tmp_path: Path, expect: str, valid: bool, message: str
) -> None:
    document = """
instrumented_library: demo
instrumentation_library: demo-instrumentation
scenarios:
  client:
    run: run
    spans:
      - match: {kind: CLIENT}
        expect:
""" + indent(expect, "          ")
    if not valid:
        with pytest.raises(SpecError, match=message):
            load_spec(write(tmp_path, document))
        return
    span = load_spec(write(tmp_path, document)).scenarios["client"].spans
    assert span is not None
    assert span[0].count == (1 if expect.startswith("count: 1") else None)


@pytest.mark.parametrize(
    ("contract", "package", "message"),
    [
        ("scenarios: []", "scenario_run: run", "declares no scenarios"),
        ("[]", "scenario_run: run", "expected a mapping"),
        (
            "scenarios:\n  - description: test\n    action: {}\n    expect: {}",
            "scenario_run: run",
            "non-empty mapping",
        ),
        (
            "scenarios:\n  - description: test\n    action: {kind: request}",
            "scenario_run: run",
            "expect is required",
        ),
        (
            "scenarios:\n  - description: test\n    action: {kind: request}\n    expect: {}",
            "",
            "scenario_run is required",
        ),
        (
            "scenarios:\n  - description: test\n    action: {kind: request}\n    expect: {}",
            "scenario_run: run\nscenarios: {local: {run: local}}",
            "cannot be combined",
        ),
        (
            "scenarios:\n  - description: test\n    action: {kind: request}\n    expect: {}",
            'scenario_run: run\nscenarios: {"0000": {run: other}}',
            "unknown key",
        ),
        (
            "scenarios:\n  - description: test\n    action: {kind: request}\n    expect: {}",
            "scenario_run: run\nscenarios: {0000: {}, bad: {}}",
            "indexed keys must be quoted strings",
        ),
        (
            "scenarios:\n  - description: test\n    action: {kind: request}\n    expect: {}",
            'scenario_run: ""',
            "non-empty command",
        ),
        (
            "scenarios:\n  - description: test\n    action: {kind: request}\n    expect: {}",
            "scenario_run: []",
            "non-empty command",
        ),
        (
            "scenarios: {client: {events: []}}",
            "scenario_run: run",
            "requires an indexed contract",
        ),
        (
            "- description: test\n  action: {kind: request}\n  expect: {}",
            "scenario_run: run",
            "expected a mapping",
        ),
        (
            "scenarios:\n  - description: test\n    action: {kind: request}\n    expect: {}\n    id: authored",
            "scenario_run: run",
            "unknown key",
        ),
        (
            "scenarios:\n  - description: test\n    action: {kind: request}\n    expect: {run: local}",
            "scenario_run: run",
            "unknown key",
        ),
        (
            "scenarios:\n  - action: {kind: request}\n    expect: {}",
            "scenario_run: run",
            "description is required",
        ),
        (
            "scenarios:\n  - description: test\n    expect: {}",
            "scenario_run: run",
            "expected a mapping",
        ),
        (
            "scenarios:\n  - description: test\n    action: request\n    expect: {}",
            "scenario_run: run",
            "expected a mapping",
        ),
        (
            "scenarios:\n  - description: test\n    action: {date: 2026-01-01}\n    expect: {}",
            "scenario_run: run",
            "represented as JSON",
        ),
        (
            "scenarios:\n  - description: test\n    action: {kind: request}\n    expect: []",
            "scenario_run: run",
            "expected a mapping",
        ),
    ],
)
def test_invalid_scenario_list_contract_raises(
    tmp_path: Path, contract: str, package: str, message: str
) -> None:
    (tmp_path / "client.yaml").write_text(contract)

    with pytest.raises(SpecError, match=message):
        load_spec(
            write(
                tmp_path,
                f"""
instrumented_library: demo
instrumentation_library: demo-instrumentation
scenario_contract: client.yaml
{package}
""",
            )
        )


def test_local_scenario_replaces_a_contract_expectation(
    tmp_path: Path,
) -> None:
    (tmp_path / "client.yaml").write_text(
        """
scenarios:
  client:
    metrics:
      - http.client.request.duration
"""
    )
    spec = load_spec(
        write(
            tmp_path,
            """
instrumented_library: demo
instrumentation_library: demo-instrumentation
scenario_contract: client.yaml
scenarios:
  client:
    run: python client.py
    metrics: []
""",
        )
    )

    assert spec.scenarios["client"].metrics == ()


@pytest.mark.parametrize(
    ("contract", "message"),
    [
        pytest.param(
            "server: {}\nscenarios: {client: {spans: []}}",
            "unknown key",
            id="unknown-contract-key",
        ),
        pytest.param(
            "scenarios: {client: {run: python client.py}}",
            "unknown key",
            id="contract-command",
        ),
        pytest.param(
            "scenarios: {}",
            "declares no scenarios",
            id="empty-contract",
        ),
    ],
)
def test_invalid_scenario_contract_raises(
    tmp_path: Path, contract: str, message: str
) -> None:
    (tmp_path / "client.yaml").write_text(contract)

    with pytest.raises(SpecError, match=message):
        load_spec(
            write(
                tmp_path,
                """
instrumented_library: demo
instrumentation_library: demo-instrumentation
scenario_contract: client.yaml
scenarios:
  client:
    run: python client.py
""",
            )
        )


def test_missing_scenario_contract_raises(tmp_path: Path) -> None:
    with pytest.raises(SpecError, match="missing.yaml not found"):
        load_spec(
            write(
                tmp_path,
                """
instrumented_library: demo
instrumentation_library: demo-instrumentation
scenario_contract: missing.yaml
scenarios:
  client:
    run: python client.py
""",
            )
        )


def test_command_may_be_a_list(tmp_path: Path) -> None:
    spec = load_spec(
        write(
            tmp_path,
            """
instrumented_library: demo
instrumentation_library: demo-instrumentation
scenarios:
  inference:
    run: ["python", "a b.py"]
""",
        )
    )

    assert spec.scenarios["inference"].run == ("python", "a b.py")


def test_package_may_select_otlp_http_protobuf(tmp_path: Path) -> None:
    spec = load_spec(
        write(
            tmp_path,
            """
instrumented_library: demo
instrumentation_library: demo-instrumentation
otlp_protocol: http/protobuf
scenarios:
  inference:
    run: python inference.py
""",
        )
    )

    assert spec.otlp_protocol == "http/protobuf"


def test_span_expectation(tmp_path: Path) -> None:
    spec = load_spec(
        write(
            tmp_path,
            MINIMAL
            + """
    spans:
      - match:
          attributes:
            gen_ai.operation.name: chat
          kind: CLIENT
        expect:
          count: 2
          attributes:
            gen_ai.tool.name: {distinct: 2}
            server.address: {present: true}
            gen_ai.request.model: gpt-4o-mini
""",
        )
    )

    spans = spec.scenarios["inference"].spans
    assert spans is not None
    (expectation,) = spans
    assert expectation.count == 2
    assert expectation.match.kind == "CLIENT"
    assert expectation.match.attributes == {"gen_ai.operation.name": "chat"}
    assert expectation.attributes["gen_ai.tool.name"].distinct == 2
    assert expectation.attributes["server.address"].present is True
    assert expectation.attributes["gen_ai.request.model"].equals == (
        "gpt-4o-mini"
    )


def test_span_keys_survive_separators_in_a_value() -> None:
    """The keys land in a committed data file; two selections can't collide."""
    one = SpanMatch(attributes={"a": "x,b=y"})
    two = SpanMatch(attributes={"a": "x", "b": "y"})

    assert one.key() != two.key()
    assert SpanMatch(attributes={"name": "query"}).key() != (
        SpanMatch(attributes={}, name="query").key()
    )
    # Same facets, same bytes, whatever order they were declared in.
    assert SpanMatch(attributes={"b": "2", "a": "1"}).key() == (
        SpanMatch(attributes={"a": "1", "b": "2"}).key()
    )


@pytest.mark.parametrize(
    ("document", "message"),
    [
        pytest.param("scenarios: {}", "instrumented_library", id="no-library"),
        pytest.param(
            "instrumented_library: demo\nscenarios:\n  a:\n    run: x",
            "instrumentation_library",
            id="no-instrumentation-library",
        ),
        pytest.param(
            "instrumented_library: demo\ninstrumentation_library: demo-instrumentation",
            "no scenarios",
            id="no-scenarios",
        ),
        pytest.param(
            "instrumented_library: demo\ninstrumentation_library: demo-instrumentation\nscenarios:\n  a: {}",
            "run is required",
            id="scenario-without-run",
        ),
        pytest.param(
            "instrumented_library: demo\ninstrumentation_library: demo-instrumentation\nnonsense: 1\nscenarios:\n  a:\n    run: x",
            "unknown key",
            id="unknown-top-level-key",
        ),
        pytest.param(
            "instrumented_library: demo\ninstrumentation_library: demo-instrumentation\nscenarios:\n  a:\n    run: x\n    span: []",
            "unknown key",
            id="misspelled-scenario-key",
        ),
        pytest.param(
            "instrumented_library: demo\ninstrumentation_library: demo-instrumentation\nenv:\n  PORT: 8080\nscenarios:\n  a:\n    run: x",
            "must be strings",
            id="unquoted-env-number",
        ),
        pytest.param(
            "instrumented_library: demo\ninstrumentation_library: demo-instrumentation\nscenarios:\n  a:\n    run: x\n"
            "    spans:\n      - expect: {count: 1}",
            "match is required",
            id="span-without-match",
        ),
        pytest.param(
            "instrumented_library: demo\ninstrumentation_library: demo-instrumentation\nscenarios:\n  a:\n    run: x\n"
            "    spans:\n      - match:\n          attributes: {}\n"
            "        expect: {count: 1}",
            "at least one thing to match on",
            id="empty-match",
        ),
        pytest.param(
            "instrumented_library: demo\ninstrumentation_library: demo-instrumentation\nscenarios:\n  a:\n    run: x\n"
            "    spans:\n      - match:\n          kind: CLIENT\n"
            "        expect: {}",
            "count is required",
            id="span-without-count",
        ),
        pytest.param(
            "instrumented_library: demo\ninstrumentation_library: demo-instrumentation\nscenarios:\n  a:\n    run: x\n"
            "    expected_violations:\n      - id: some_advice",
            "reason is required",
            id="violation-without-reason",
        ),
        pytest.param(
            "instrumented_library: demo\ninstrumentation_library: demo-instrumentation\nscenarios:\n  a:\n    run: x\n    events: notalist",
            "expected a list",
            id="events-not-a-list",
        ),
        pytest.param(
            "instrumented_library: demo\ninstrumentation_library: demo-instrumentation\nserver:\n  url_var: BASE_URL\nscenarios:\n"
            "  a:\n    run: x",
            r"server.*unknown key.*url_var",
            id="unknown-server-key",
        ),
        pytest.param(
            "instrumented_library: demo\ninstrumentation_library: demo-instrumentation\notlp_protocol: http/json\nscenarios:\n"
            "  a:\n    run: x",
            "expected 'grpc' or 'http/protobuf'",
            id="unknown-otlp-protocol",
        ),
        pytest.param(
            "instrumented_library: demo\ninstrumentation_library: demo-instrumentation\notlp_protocol: [grpc]\nscenarios:\n"
            "  a:\n    run: x",
            "expected 'grpc' or 'http/protobuf'",
            id="non-string-otlp-protocol",
        ),
    ],
)
def test_invalid_spec_raises(
    tmp_path: Path, document: str, message: str
) -> None:
    with pytest.raises(SpecError, match=message):
        load_spec(write(tmp_path, document))


def test_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(SpecError, match="not found"):
        load_spec(tmp_path)


def test_matcher_wants_exactly_one_form(tmp_path: Path) -> None:
    with pytest.raises(SpecError, match="exactly one"):
        load_spec(
            write(
                tmp_path,
                MINIMAL
                + """
    spans:
      - match:
          kind: CLIENT
        expect:
          count: 1
          attributes:
            a: {present: true, distinct: 2}
""",
            )
        )


class TestOver:
    """A package's block falls back to the runner's defaults, field by field."""

    def test_weaver_takes_defaults_per_field(self) -> None:
        merged = WeaverSpec(registry="mine").over(
            WeaverSpec(registry="theirs", policies=("theirs",), config="theirs")
        )

        assert merged.registry == "mine"
        assert merged.policies == ("theirs",)
        assert merged.config == "theirs"

    def test_server_without_run_takes_every_default(self) -> None:
        defaults = ServerSpec(run=("serve",), health="/ready")

        assert ServerSpec().over(defaults) == defaults

    def test_a_package_may_override_only_the_health_path(self) -> None:
        """The runner's server, checked at a different endpoint."""
        merged = ServerSpec(health="/ready").over(ServerSpec(run=("theirs",)))

        assert merged.run == ("theirs",)
        assert merged.health_path == "/ready"

    def test_undeclared_fields_fall_back_to_the_built_in_defaults(
        self,
    ) -> None:
        spec = ServerSpec(run=("serve",))

        assert spec.health_path == "/health"


def test_server_block_may_declare_only_a_health_path(tmp_path: Path) -> None:
    spec = load_spec(
        write(
            tmp_path,
            """
instrumented_library: demo
instrumentation_library: demo-instrumentation
server:
  health: /ready
scenarios:
  a:
    run: x
""",
        )
    )

    assert spec.server.run is None
    assert spec.server.health_path == "/ready"


def test_a_violation_context_is_optional_and_distinct_from_an_empty_one(
    tmp_path: Path,
) -> None:
    """Omitted means "any context"; `{}` means "the finding carried none"."""
    spec = load_spec(
        write(
            tmp_path,
            """
instrumented_library: demo
instrumentation_library: demo-instrumentation
scenarios:
  inference:
    run: x
    expected_violations:
      - id: missing_attribute
        reason: the implementation's own namespace
      - id: genai_span_status_ok_set_by_instrumentation
        context: {}
        reason: carries no context
      - id: genai_span_kind_unexpected
        context: {kind: internal}
        reason: known
""",
        )
    )

    bulk, empty, exact = spec.scenarios["inference"].expected_violations
    assert bulk.context is None
    assert empty.context == {}
    assert exact.context == {"kind": "internal"}


PACKAGE_VIOLATIONS = """
instrumented_library: demo
instrumentation_library: demo-instrumentation
expected_violations:
  - id: missing_attribute
    reason: the implementation's own namespace, everywhere
scenarios:
  inference:
    run: x
  tool_calling:
    run: x
    expected_violations:
      - id: genai_span_kind_unexpected
        context: {kind: internal}
        reason: only this one
"""


def test_package_violations_reach_every_scenario(tmp_path: Path) -> None:
    spec = load_spec(write(tmp_path, PACKAGE_VIOLATIONS))

    inference = spec.scenarios["inference"]
    tool_calling = spec.scenarios["tool_calling"]

    assert [v.id for v in spec.expected_violations] == ["missing_attribute"]
    # Inherited stays separate from a scenario's own: only its own are
    # required to still be reported.
    assert [v.id for v in inference.inherited_violations] == [
        "missing_attribute"
    ]
    assert inference.expected_violations == ()
    assert [v.id for v in tool_calling.inherited_violations] == [
        "missing_attribute"
    ]
    assert [v.id for v in tool_calling.expected_violations] == [
        "genai_span_kind_unexpected"
    ]


def test_redeclaring_a_package_violation_in_a_scenario_is_an_error(
    tmp_path: Path,
) -> None:
    """Two reasons for one id, and no way to tell which still applies."""
    document = """
instrumented_library: demo
instrumentation_library: demo-instrumentation
expected_violations:
  - id: missing_attribute
    reason: everywhere
scenarios:
  inference:
    run: x
    expected_violations:
      - id: missing_attribute
        context: {attribute_key: llm.system}
        reason: here too
"""

    with pytest.raises(SpecError, match="already declared"):
        load_spec(write(tmp_path, document))


@pytest.mark.parametrize(
    ("declared", "expected"),
    [("policies: one", ("one",)), ("policies: [one, two]", ("one", "two"))],
)
def test_weaver_policies_take_one_path_or_a_list(
    tmp_path: Path, declared: str, expected: tuple[str, ...]
) -> None:
    spec = load_spec(write(tmp_path, f"{MINIMAL}weaver:\n  {declared}\n"))

    assert spec.weaver.policies == expected


@pytest.mark.parametrize("declared", ["policies: []", "policies: [one, 2]"])
def test_weaver_policies_reject_empty_or_non_strings(
    tmp_path: Path, declared: str
) -> None:
    with pytest.raises(SpecError, match="policies"):
        load_spec(write(tmp_path, f"{MINIMAL}weaver:\n  {declared}\n"))
