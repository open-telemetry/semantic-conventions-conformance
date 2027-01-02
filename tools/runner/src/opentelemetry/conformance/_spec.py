# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""``conformance.yaml`` → frozen dataclasses.

Keys are validated strictly: an unknown or misspelled key raises instead of
silently weakening the check it was meant to tighten.
"""

from __future__ import annotations

import json
import shlex
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, Mapping, Sequence, cast

import yaml

from ._spans import span_kind

SPEC_FILE = "conformance.yaml"
OtlpProtocol = Literal["grpc", "http/protobuf"]
DEFAULT_OTLP_PROTOCOL: OtlpProtocol = "grpc"
_SCENARIO_CONTRACT_KEYS = ("spans", "metrics", "events")
CONTRACT_ATTRIBUTE_IDS = (
    "contract_attribute_assertion_failed",
    "contract_attribute_mismatch",
)


class SpecError(ValueError):
    """The package's ``conformance.yaml`` is invalid."""


@dataclass(frozen=True)
class AttributeMatcher:
    """One expectation about an attribute across the matched spans."""

    equals: object | None = None
    present: bool | None = None
    distinct: int | None = None
    optional: bool = False

    def describe(self) -> str:
        if self.present is not None:
            return f"present={self.present}"
        if self.distinct is not None:
            return f"{self.distinct} distinct values"
        return f"== {self.equals!r}"


@dataclass(frozen=True)
class InstrumentationScopeExpectation:
    """Expectations for a signal's instrumentation scope."""

    name: AttributeMatcher | None = None
    version: AttributeMatcher | None = None
    schema_url: AttributeMatcher | None = None


@dataclass(frozen=True)
class SpanMatch:
    """What selects a span — every declared facet has to hold.

    Facets are named rather than flattened into one namespace so selecting on
    the span name or kind doesn't collide with an attribute of the same name.
    """

    attributes: Mapping[str, object]
    kind: str | None = None
    type: str | None = None
    name: str | None = None

    def selects(
        self, name: str, kind: str, attributes: Mapping[str, object]
    ) -> bool:
        return (
            (self.name is None or self.name == name)
            and (self.kind is None or span_kind(self.kind) == span_kind(kind))
            and all(
                attributes.get(key) == value
                for key, value in self.attributes.items()
            )
        )

    def key(self) -> tuple[str, str]:
        """A stable identifier for what this selects.

        JSON rather than a joined string: a value containing the separator
        would otherwise read back as a different selection — or collide with
        one. Used to group and order, never written out.
        """
        return (
            json.dumps(
                dict(self._facets()),
                sort_keys=True,
                separators=(",", ":"),
                default=repr,
            ),
            self.name or "",
        )

    def as_dict(self) -> dict[str, object]:
        """This selection the way ``conformance.yaml`` writes it."""
        selection: dict[str, object] = {}
        if self.attributes:
            selection["attributes"] = dict(sorted(self.attributes.items()))
        if self.kind is not None:
            selection["kind"] = self.kind
        if self.name is not None:
            selection["name"] = self.name
        if self.type is not None:
            selection["type"] = self.type
        return selection

    def describe(self) -> str:
        facets = self._facets()
        if self.name is not None:
            facets.append(("name", self.name))
        return ", ".join(f"{key}={value!r}" for key, value in facets)

    def _facets(self) -> list[tuple[str, object]]:
        facets: list[tuple[str, object]] = list(self.attributes.items())
        if self.kind is not None:
            facets.append(("kind", self.kind))
        if self.type is not None:
            facets.append(("type", self.type))
        return facets


@dataclass(frozen=True)
class SpanExpectation:
    """How many spans ``match`` selects, and what they must carry.

    The two halves are declared separately — ``match`` selects, ``expect``
    asserts — so an attribute used to find a span reads differently from one
    being checked on it. Every span in the report must be selected by some
    expectation, keeping the check exact when assertions are present.
    """

    match: SpanMatch
    count: int | None = None
    attributes: Mapping[str, AttributeMatcher] = field(
        default_factory=dict[str, AttributeMatcher]
    )
    instrumentation_scope: InstrumentationScopeExpectation | None = None
    semantic_conventions: Mapping[str, AttributeMatcher] = field(
        default_factory=dict[str, AttributeMatcher]
    )

    def describe(self) -> str:
        return self.match.describe()


@dataclass(frozen=True)
class SignalMatch:
    """What selects a metric data point or an event record.

    The attributes are those of one data point or one log record, never the
    union across several.
    """

    name: str
    attributes: Mapping[str, object] = field(default_factory=dict[str, object])

    def selects(self, name: str, attributes: Mapping[str, object]) -> bool:
        return self.name == name and all(
            attributes.get(key) == value
            for key, value in self.attributes.items()
        )

    def as_dict(self) -> dict[str, object]:
        """This selection the way ``conformance.yaml`` writes it."""
        selection: dict[str, object] = {"name": self.name}
        if self.attributes:
            selection["attributes"] = dict(sorted(self.attributes.items()))
        return selection

    def describe(self) -> str:
        return ", ".join(
            f"{key}={value!r}"
            for key, value in (("name", self.name), *self.attributes.items())
        )


@dataclass(frozen=True)
class SignalExpectation:
    """What every metric data point or event record ``match`` selects carries.

    Without ``attributes`` it only declares the name, which allows the signal
    without requiring it.
    """

    match: SignalMatch
    attributes: Mapping[str, AttributeMatcher] = field(
        default_factory=dict[str, AttributeMatcher]
    )


@dataclass(frozen=True)
class ExpectedViolation:
    """One known-and-accepted semconv violation, or a class of them.

    Matched on weaver's advice ``id`` plus the full ``context`` — a substring
    of the message can match a different finding. ``signal_name`` is
    deliberately not matched: it embeds run-specific detail, such as the span
    name a GenAI finding was raised on.

    ``context`` is optional, and leaving it out accepts *every* finding with
    that ``id`` — the right shape when the findings are one gap seen many
    times, and the wrong one otherwise, because a declaration matching a whole
    class stops reporting when the class shrinks. It still fails once the
    class empties, which keeps suppressions from outliving the gap.

    Contract attribute findings match on the declared context keys only, so
    leaving out ``scenario`` or ``match`` accepts the gap everywhere.
    """

    id: str
    context: Mapping[str, object] | None
    reason: str

    def describe(self) -> str:
        if self.context is None:
            return f"[{self.id}] any context"
        return f"[{self.id}] context={dict(self.context)!r}"


@dataclass(frozen=True)
class ScenarioSpec:
    """One scenario's expectations.

    ``spans``, ``metrics`` and ``events`` are ``None`` when the scenario
    doesn't declare them, which means "not checked" — a scenario with no
    expectations at all only has to run and stay free of semconv violations.
    Declaring one makes its check exact. A plain string under ``metrics`` or
    ``events`` is a name the scenario must emit.

    ``action`` is the protocol-neutral mapping from an indexed contract. The
    runner passes only the selected mapping to the scenario process as JSON.

    ``expected_violations`` are this scenario's own and are checked both ways:
    reported, they pass; no longer reported, the run says to remove them.
    ``inherited_violations`` come from the package and only ever suppress —
    a gap the package declares because it is everywhere shouldn't fail the one
    scenario that happens not to reach it.
    """

    name: str
    directory: Path
    env: Mapping[str, str]
    run: tuple[str, ...]
    spans: tuple[SpanExpectation, ...] | None
    metrics: tuple[str | SignalExpectation, ...] | None
    events: tuple[str | SignalExpectation, ...] | None
    expected_violations: tuple[ExpectedViolation, ...]
    inherited_violations: tuple[ExpectedViolation, ...] = ()
    description: str = ""
    index: int | None = None
    action: Mapping[str, object] | None = None

    @property
    def display_name(self) -> str:
        """A human label that keeps an indexed scenario unambiguous."""
        description = self.description or self.name
        if self.index is None:
            return description
        return f"[{self.index}] {description}"


@dataclass(frozen=True)
class WeaverSpec:
    """Which registry weaver validates against, and with which policies.

    Every field is optional so a package declares only what differs from the
    defaults its runner supplies. Relative paths resolve against the package
    directory; values may reference injected variables as ``${NAME}``, since a
    registry is often provisioned at run time rather than committed.
    """

    registry: str | None = None
    # Each a directory (or one file) of advice policies, loaded together.
    policies: tuple[str, ...] = ()
    advice_data: str | None = None
    config: str | None = None

    def over(self, defaults: WeaverSpec) -> WeaverSpec:
        """This spec's fields, falling back to ``defaults`` field by field."""
        return WeaverSpec(
            registry=self.registry or defaults.registry,
            policies=self.policies or defaults.policies,
            advice_data=self.advice_data or defaults.advice_data,
            config=self.config or defaults.config,
        )


DEFAULT_HEALTH_PATH = "/health"


@dataclass(frozen=True)
class ServerSpec:
    """A server started for the session, reachable by the scenarios.

    ``run`` is told which port to listen on through ``${PORT}``, and its base
    URL is published to the scenarios as ``${MOCK_SERVER_URL}``. It inherits this
    process's environment; anything else it needs it carries itself, e.g.
    ``env VAR=value the-server --port ${PORT}``.

    Every field is ``None`` until declared, so a package can override one of
    them — a different health endpoint for the runner's server, say — without
    restating the rest. Read the resolved health endpoint through
    :attr:`health_path`.
    """

    run: tuple[str, ...] | None = None
    health: str | None = None

    @property
    def health_path(self) -> str:
        return self.health or DEFAULT_HEALTH_PATH

    def over(self, defaults: ServerSpec) -> ServerSpec:
        """This spec's fields, falling back to ``defaults`` field by field."""
        return ServerSpec(
            run=self.run or defaults.run,
            health=self.health or defaults.health,
        )


@dataclass(frozen=True)
class PackageSpec:
    instrumented_library: str
    instrumentation_library: str
    directory: Path
    env: Mapping[str, str]
    weaver: WeaverSpec
    server: ServerSpec
    setup: tuple[str, ...] | None
    scenarios: Mapping[str, ScenarioSpec]
    # Also merged into every scenario as ``inherited_violations``.
    expected_violations: tuple[ExpectedViolation, ...] = ()
    # Which wrapper supplies the registry and the reduction (see
    # :mod:`._runners`). None means the caller supplies all available runners.
    runner: str | None = None
    otlp_protocol: OtlpProtocol = DEFAULT_OTLP_PROTOCOL
    runner_config: Mapping[str, object] = field(
        default_factory=dict[str, object]
    )


def _require_mapping(value: object, where: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise SpecError(
            f"{where}: expected a mapping, got {type(value).__name__}"
        )
    return cast("Mapping[str, object]", value)


def _require_list(value: object, where: str) -> list[object]:
    if not isinstance(value, list):
        raise SpecError(
            f"{where}: expected a list, got {type(value).__name__}"
        )
    return cast("list[object]", value)


def _parse_action(value: object, where: str) -> Mapping[str, object]:
    action = _require_mapping(value, where)
    if not action:
        raise SpecError(f"{where}: expected a non-empty mapping")
    try:
        encoded = json.dumps(
            action,
            allow_nan=False,
            separators=(",", ":"),
            sort_keys=True,
        )
    except (TypeError, ValueError) as error:
        raise SpecError(
            f"{where}: expected values that can be represented as JSON: {error}"
        ) from error
    decoded = json.loads(encoded)
    if decoded != action:
        raise SpecError(
            f"{where}: expected an object with string keys and JSON values"
        )
    return cast("Mapping[str, object]", decoded)


def _check_keys(
    mapping: Mapping[str, object], allowed: Sequence[str], where: str
) -> None:
    unknown = sorted(set(mapping) - set(allowed))
    if unknown:
        raise SpecError(
            f"{where}: unknown key(s) {unknown}; allowed: {sorted(allowed)}"
        )


def _optional_string(
    mapping: Mapping[str, object], key: str, where: str
) -> str | None:
    value = mapping.get(key)
    if value is None:
        return None
    if not isinstance(value, str) or not value:
        raise SpecError(f"{where}.{key}: expected a non-empty string")
    return value


def _optional_strings(
    mapping: Mapping[str, object], key: str, where: str
) -> tuple[str, ...]:
    """A string or a list of strings, as a tuple."""
    value = mapping.get(key)
    if value is None:
        return ()
    values = (
        cast("list[object]", value) if isinstance(value, list) else [value]
    )
    strings = [v for v in values if isinstance(v, str) and v]
    if not values or len(strings) != len(values):
        raise SpecError(
            f"{where}.{key}: expected a non-empty string or list of strings"
        )
    return tuple(strings)


def _required_string(
    mapping: Mapping[str, object], key: str, where: str
) -> str:
    value = _optional_string(mapping, key, where)
    if value is None:
        raise SpecError(f"{where}.{key} is required")
    return value


def _parse_command(value: object, where: str) -> tuple[str, ...]:
    """A command is a shell-style string, or an already-split list."""
    if isinstance(value, str):
        command = tuple(shlex.split(value))
    else:
        command = _parse_string_list(
            value, f"{where} (a command string or list)"
        )
    if not command:
        raise SpecError(f"{where}: expected a non-empty command")
    return command


def _parse_matcher(value: object, where: str) -> AttributeMatcher:
    if not isinstance(value, Mapping):
        return AttributeMatcher(equals=value)

    matcher = cast("Mapping[str, object]", value)
    _check_keys(matcher, ("present", "distinct"), where)
    if len(matcher) != 1:
        raise SpecError(f"{where}: expected exactly one of present/distinct")
    if "present" in matcher:
        present = matcher["present"]
        if not isinstance(present, bool):
            raise SpecError(f"{where}: present must be a boolean")
        return AttributeMatcher(present=present)
    distinct = matcher["distinct"]
    if not isinstance(distinct, int) or isinstance(distinct, bool):
        raise SpecError(f"{where}: distinct must be an integer")
    return AttributeMatcher(distinct=distinct)


def _parse_scope_field(value: object, where: str) -> AttributeMatcher:
    if isinstance(value, str) and value:
        return AttributeMatcher(equals=value)
    if not isinstance(value, Mapping):
        raise SpecError(
            f"{where}: expected a non-empty string or a presence matcher"
        )

    matcher = cast("Mapping[str, object]", value)
    _check_keys(matcher, ("present",), where)
    if set(matcher) != {"present"} or not isinstance(matcher["present"], bool):
        raise SpecError(f"{where}: present must be a boolean")
    return AttributeMatcher(present=matcher["present"])


def _parse_semantic_matcher(value: object, where: str) -> AttributeMatcher:
    if isinstance(value, Mapping) and "if_present" in value:
        matcher = cast("Mapping[str, object]", value)
        _check_keys(matcher, ("if_present",), where)
        expected = matcher["if_present"]
        if isinstance(expected, Mapping):
            raise SpecError(f"{where}.if_present: expected an attribute value")
        return AttributeMatcher(equals=expected, optional=True)
    return _parse_matcher(cast("object", value), where)


def _parse_instrumentation_scope(
    value: object, where: str
) -> InstrumentationScopeExpectation:
    scope = _require_mapping(value, where)
    _check_keys(scope, ("name", "version", "schema_url"), where)
    if not scope:
        raise SpecError(f"{where}: declare at least one field to check")
    expectation = InstrumentationScopeExpectation(
        name=_parse_scope_field(scope["name"], f"{where}.name")
        if "name" in scope
        else None,
        version=_parse_scope_field(scope["version"], f"{where}.version")
        if "version" in scope
        else None,
        schema_url=_parse_scope_field(
            scope["schema_url"], f"{where}.schema_url"
        )
        if "schema_url" in scope
        else None,
    )
    return expectation


def _parse_match(value: object, where: str) -> SpanMatch:
    match = _require_mapping(value or {}, where)
    _check_keys(match, ("attributes", "kind", "name", "type"), where)
    attributes = _require_mapping(
        match.get("attributes") or {}, f"{where}.attributes"
    )
    name = _optional_string(match, "name", where)
    if not attributes and "kind" not in match and name is None:
        raise SpecError(f"{where}: declare at least one thing to match on")
    return SpanMatch(
        attributes=dict(attributes),
        kind=_optional_string(match, "kind", where),
        type=_optional_string(match, "type", where),
        name=name,
    )


def _parse_span(value: object, where: str) -> SpanExpectation:
    span = _require_mapping(value, where)
    _check_keys(span, ("match", "expect"), where)
    if "match" not in span:
        raise SpecError(f"{where}: match is required")

    match = _parse_match(span["match"], f"{where}.match")
    if "expect" not in span:
        return SpanExpectation(match=match)

    expect = _require_mapping(span["expect"], f"{where}.expect")
    _check_keys(
        expect,
        (
            "count",
            "attributes",
            "instrumentation_scope",
            "semantic_conventions",
        ),
        f"{where}.expect",
    )
    count: int | None = None
    if "count" in expect:
        value = expect["count"]
        if not isinstance(value, int) or isinstance(value, bool):
            raise SpecError(
                f"{where}.expect: count is required and must be an integer"
            )
        count = value
    elif not expect.get("semantic_conventions"):
        raise SpecError(
            f"{where}.expect: count is required and must be an integer"
        )
    if count is None and (
        "attributes" in expect or "instrumentation_scope" in expect
    ):
        raise SpecError(f"{where}.expect: count is required for hard assertions")
    attributes = _require_mapping(
        expect.get("attributes") or {}, f"{where}.expect.attributes"
    )
    semantic_conventions: Mapping[str, object] = (
        _require_mapping(
            expect["semantic_conventions"],
            f"{where}.expect.semantic_conventions",
        )
        if "semantic_conventions" in expect
        else {}
    )
    return SpanExpectation(
        match=match,
        count=count,
        attributes={
            name: _parse_matcher(matcher, f"{where}.expect.attributes.{name}")
            for name, matcher in attributes.items()
        },
        semantic_conventions={
            name: _parse_semantic_matcher(
                matcher, f"{where}.expect.semantic_conventions.{name}"
            )
            for name, matcher in semantic_conventions.items()
        },
        instrumentation_scope=_parse_instrumentation_scope(
            expect["instrumentation_scope"],
            f"{where}.expect.instrumentation_scope",
        )
        if "instrumentation_scope" in expect
        else None,
    )


def _parse_violation(value: object, where: str) -> ExpectedViolation:
    violation = _require_mapping(value, where)
    _check_keys(violation, ("id", "context", "reason"), where)
    # Absent and empty are different: `context: {}` still means "the finding
    # carried no context", while leaving it out accepts any context.
    context = (
        dict(_require_mapping(violation["context"], f"{where}.context"))
        if "context" in violation
        else None
    )
    violation_id = _required_string(violation, "id", where)
    # Without one it would downgrade every hard attribute assertion.
    if violation_id == "contract_attribute_assertion_failed" and not (
        context and "attribute_key" in context
    ):
        raise SpecError(f"{where}: {violation_id} requires context.attribute_key")
    return ExpectedViolation(
        id=violation_id,
        context=context,
        reason=_required_string(violation, "reason", where),
    )


def _parse_env(value: object, where: str) -> dict[str, str]:
    parsed: dict[str, str] = {}
    for name, entry in _require_mapping(value or {}, where).items():
        if not isinstance(entry, str):
            raise SpecError(
                f"{where}.{name}: environment values must be strings — quote "
                f"{entry!r}"
            )
        parsed[name] = entry
    return parsed


def _parse_weaver(value: object, where: str) -> WeaverSpec:
    weaver = _require_mapping(value or {}, where)
    _check_keys(
        weaver, ("registry", "policies", "advice_data", "config"), where
    )
    return WeaverSpec(
        registry=_optional_string(weaver, "registry", where),
        policies=_optional_strings(weaver, "policies", where),
        advice_data=_optional_string(weaver, "advice_data", where),
        config=_optional_string(weaver, "config", where),
    )


def _parse_server(value: object, where: str) -> ServerSpec:
    server = _require_mapping(value or {}, where)
    _check_keys(server, ("run", "health"), where)
    return ServerSpec(
        run=_parse_command(server["run"], f"{where}.run")
        if "run" in server
        else None,
        health=_optional_string(server, "health", where),
    )


def _parse_otlp_protocol(
    mapping: Mapping[str, object], where: str
) -> OtlpProtocol:
    value = mapping.get("otlp_protocol", DEFAULT_OTLP_PROTOCOL)
    if not isinstance(value, str) or value not in {"grpc", "http/protobuf"}:
        raise SpecError(
            f"{where}.otlp_protocol: expected 'grpc' or 'http/protobuf'"
        )
    return cast("OtlpProtocol", value)


def _parse_string_list(value: object, where: str) -> tuple[str, ...]:
    if value is None:
        return ()
    items = _require_list(value, where)
    if not all(isinstance(item, str) for item in items):
        raise SpecError(f"{where}: expected a list of strings")
    return tuple(cast("list[str]", items))


def _parse_signal(value: object, where: str) -> str | SignalExpectation:
    if isinstance(value, str):
        return value
    if not isinstance(value, Mapping):
        raise SpecError(
            f"{where}: expected a name or a match/expect mapping, "
            f"got {type(value).__name__}"
        )
    signal = cast("Mapping[str, object]", value)
    _check_keys(signal, ("match", "expect"), where)
    if "match" not in signal:
        raise SpecError(f"{where}: match is required")

    match = _require_mapping(signal["match"], f"{where}.match")
    _check_keys(match, ("name", "attributes"), f"{where}.match")
    selected = SignalMatch(
        name=_required_string(match, "name", f"{where}.match"),
        attributes=dict(
            _require_mapping(
                match.get("attributes") or {}, f"{where}.match.attributes"
            )
        ),
    )
    if "expect" not in signal:
        if selected.attributes:
            # Allowing a signal goes by name, so these would do nothing.
            raise SpecError(
                f"{where}.match: attributes need an expect to select for"
            )
        return SignalExpectation(match=selected)

    expect = _require_mapping(signal["expect"], f"{where}.expect")
    _check_keys(expect, ("attributes",), f"{where}.expect")
    attributes = _require_mapping(
        expect.get("attributes") or {}, f"{where}.expect.attributes"
    )
    if not attributes:
        raise SpecError(
            f"{where}.expect.attributes: declare at least one to check"
        )
    return SignalExpectation(
        match=selected,
        attributes={
            name: _parse_matcher(matcher, f"{where}.expect.attributes.{name}")
            for name, matcher in attributes.items()
        },
    )


def _parse_signals(
    value: object, where: str
) -> tuple[str | SignalExpectation, ...]:
    return tuple(
        _parse_signal(signal, f"{where}[{index}]")
        for index, signal in enumerate(
            [] if value is None else _require_list(value, where)
        )
    )


def _parse_scenario(
    name: str,
    value: object,
    directory: Path,
    where: str,
    *,
    inherited: tuple[ExpectedViolation, ...] = (),
    description: str | None = None,
    index: int | None = None,
    action: Mapping[str, object] | None = None,
) -> ScenarioSpec:
    scenario = _require_mapping(value or {}, where)
    _check_keys(
        scenario,
        ("env", "run", "spans", "metrics", "events", "expected_violations"),
        where,
    )
    spans = (
        _require_list(scenario["spans"] or [], f"{where}.spans")
        if "spans" in scenario
        else None
    )
    violations = _require_list(
        scenario.get("expected_violations") or [],
        f"{where}.expected_violations",
    )
    if "run" not in scenario:
        raise SpecError(
            f"{where}: run is required — name the command that runs this "
            "scenario, e.g. 'otel-conformance-python <scenario>.py'"
        )
    own = tuple(
        _parse_violation(violation, f"{where}.expected_violations[{index}]")
        for index, violation in enumerate(violations)
    )
    if clashing := {v.id for v in own} & {v.id for v in inherited}:
        raise SpecError(
            f"{where}.expected_violations: {sorted(clashing)} is already "
            "declared for every scenario at the top level — remove one of "
            "the two"
        )
    return ScenarioSpec(
        name=name,
        directory=directory,
        env=_parse_env(scenario.get("env"), f"{where}.env"),
        run=_parse_command(scenario["run"], f"{where}.run"),
        spans=None
        if spans is None
        else tuple(
            _parse_span(span, f"{where}.spans[{index}]")
            for index, span in enumerate(spans)
        ),
        metrics=_parse_signals(scenario["metrics"], f"{where}.metrics")
        if "metrics" in scenario
        else None,
        events=_parse_signals(scenario["events"], f"{where}.events")
        if "events" in scenario
        else None,
        expected_violations=own,
        inherited_violations=inherited,
        description=description or name,
        index=index,
        action=action,
    )


def _load_scenario_contract(
    directory: Path, value: object, where: str
) -> tuple[Path, object]:
    contract = _required_string(
        {"scenario_contract": value}, "scenario_contract", where
    )
    path = directory / contract
    if not path.is_file():
        raise SpecError(f"{path} not found")

    return path, cast(
        "object", yaml.safe_load(path.read_text(encoding="utf-8"))
    )


def _named_contract_scenarios(
    document: object, path: Path
) -> Mapping[str, object]:
    mapping = _require_mapping(document or {}, str(path))
    _check_keys(mapping, ("scenarios",), str(path))
    scenarios = _require_mapping(
        mapping.get("scenarios") or {}, f"{path}.scenarios"
    )
    if not scenarios:
        raise SpecError(f"{path}: declares no scenarios")

    for name, value in scenarios.items():
        scenario = _require_mapping(value or {}, f"{path}.scenarios.{name}")
        _check_keys(
            scenario,
            _SCENARIO_CONTRACT_KEYS,
            f"{path}.scenarios.{name}",
        )
    return scenarios


def _list_contract_scenarios(
    document: object,
    path: Path,
    run: tuple[str, ...],
    directory: Path,
    inherited: tuple[ExpectedViolation, ...],
    overrides: Mapping[str, object],
) -> Mapping[str, ScenarioSpec]:
    contract = _require_mapping(document or {}, str(path))
    entries = _require_list(contract.get("scenarios"), f"{path}.scenarios")
    if not entries:
        raise SpecError(f"{path}: declares no scenarios")

    if any(
        not isinstance(name, str)
        for name in cast("Mapping[object, object]", overrides)
    ):
        raise SpecError(
            f"{directory / SPEC_FILE}.scenarios: indexed keys must be quoted strings"
        )
    unknown = set(overrides) - {
        f"{index:04d}" for index in range(len(entries))
    }
    if unknown:
        raise SpecError(
            f"{directory / SPEC_FILE}: scenarios cannot be combined with an "
            f"indexed contract except by index; unknown: {sorted(unknown)}"
        )

    parsed: dict[str, ScenarioSpec] = {}
    for index, value in enumerate(entries):
        where = f"{path}.scenarios[{index}]"
        entry = _require_mapping(value, where)
        _check_keys(entry, ("description", "action", "expect"), where)
        description = _required_string(entry, "description", where)
        action = _parse_action(entry.get("action"), f"{where}.action")
        if "expect" not in entry:
            raise SpecError(f"{where}.expect is required")
        expect = _require_mapping(entry["expect"], f"{where}.expect")
        _check_keys(expect, _SCENARIO_CONTRACT_KEYS, f"{where}.expect")
        name = f"{index:04d}"
        override = _require_mapping(
            overrides.get(name, {}),
            f"{directory / SPEC_FILE}.scenarios.{name}",
        )
        _check_keys(
            override,
            (*_SCENARIO_CONTRACT_KEYS, "expected_violations"),
            f"{directory / SPEC_FILE}.scenarios.{name}",
        )
        merged = {**expect, **override}
        for key, value in override.items():
            if value is None:
                del merged[key]
        parsed[name] = _parse_scenario(
            name,
            {**merged, "run": list(run)},
            directory,
            where,
            inherited=inherited,
            description=description,
            index=index,
            action=action,
        )
    return parsed


def _merge_scenarios(
    contract: Mapping[str, object], declared: Mapping[str, object], path: Path
) -> Mapping[str, object]:
    merged = {
        name: dict(_require_mapping(value or {}, f"{path}.scenarios.{name}"))
        for name, value in contract.items()
    }
    for name, value in declared.items():
        scenario = dict(
            _require_mapping(value or {}, f"{path}.scenarios.{name}")
        )
        merged[name] = {**merged.get(name, {}), **scenario}
    return merged


def load_spec(directory: Path) -> PackageSpec:
    """Load ``<directory>/conformance.yaml``."""
    path = directory / SPEC_FILE
    if not path.is_file():
        raise SpecError(f"{path} not found")

    document = yaml.safe_load(path.read_text(encoding="utf-8"))
    document = _require_mapping(document or {}, str(path))
    _check_keys(
        document,
        (
            "runner",
            "runner_config",
            "scenario_contract",
            "scenario_run",
            "instrumented_library",
            "instrumentation_library",
            "otlp_protocol",
            "env",
            "weaver",
            "server",
            "setup",
            "scenarios",
            "expected_violations",
        ),
        str(path),
    )

    instrumented = _required_string(
        document, "instrumented_library", str(path)
    )
    instrumentation = _required_string(
        document, "instrumentation_library", str(path)
    )

    local_scenarios = _require_mapping(
        document.get("scenarios") or {}, f"{path}.scenarios"
    )
    inherited = tuple(
        _parse_violation(violation, f"{path}.expected_violations[{index}]")
        for index, violation in enumerate(
            _require_list(
                document.get("expected_violations") or [],
                f"{path}.expected_violations",
            )
        )
    )

    contract_document: object | None = None
    contract_path: Path | None = None
    if "scenario_contract" in document:
        contract_path, contract_document = _load_scenario_contract(
            directory,
            document["scenario_contract"],
            str(path),
        )
    contract_scenario_declarations = (
        _require_mapping(
            contract_document if contract_document is not None else {},
            str(contract_path),
        ).get("scenarios")
        if contract_path is not None
        else None
    )
    if isinstance(contract_scenario_declarations, list):
        if "scenario_run" not in document:
            raise SpecError(
                f"{path}: scenario_run is required for an indexed contract"
            )
        assert contract_path is not None
        parsed_scenarios = _list_contract_scenarios(
            cast("object", contract_document),
            contract_path,
            _parse_command(document["scenario_run"], f"{path}.scenario_run"),
            directory,
            inherited,
            local_scenarios,
        )
    else:
        if "scenario_run" in document:
            raise SpecError(
                f"{path}: scenario_run requires an indexed contract"
            )
        named_contract_scenarios: Mapping[str, object] = (
            _named_contract_scenarios(contract_document, contract_path)
            if contract_path is not None
            else {}
        )
        declared = _merge_scenarios(
            named_contract_scenarios, local_scenarios, path
        )
        if not declared:
            raise SpecError(f"{path}: declares no scenarios")
        parsed_scenarios = {
            name: _parse_scenario(
                name,
                scenario,
                directory,
                f"{path}.scenarios.{name}",
                inherited=inherited,
            )
            for name, scenario in declared.items()
        }

    return PackageSpec(
        instrumented_library=instrumented,
        instrumentation_library=instrumentation,
        directory=directory,
        runner=_optional_string(document, "runner", str(path)),
        runner_config=dict(
            _require_mapping(
                document["runner_config"], f"{path}.runner_config"
            )
        )
        if "runner_config" in document
        else {},
        env=_parse_env(document.get("env"), f"{path}.env"),
        weaver=_parse_weaver(document.get("weaver"), f"{path}.weaver"),
        server=_parse_server(document.get("server"), f"{path}.server"),
        setup=_parse_command(document["setup"], f"{path}.setup")
        if "setup" in document
        else None,
        otlp_protocol=_parse_otlp_protocol(document, str(path)),
        expected_violations=inherited,
        scenarios=parsed_scenarios,
    )


def scenarios(directory: Path) -> list[str]:
    """Scenario names declared by the package, in declaration order."""
    return list(load_spec(Path(directory)).scenarios)


def declared_runner(directory: Path) -> str | None:
    """The wrapper ``directory`` names, without validating the rest of it.

    Read on its own because the wrapper is what supplies the registry, and a
    package with no registry doesn't load — so which wrapper to open it with
    has to be answerable before the file is fully parsed.
    """
    path = Path(directory) / SPEC_FILE
    if not path.is_file():
        raise SpecError(f"{path} not found")
    document = _require_mapping(
        yaml.safe_load(path.read_text(encoding="utf-8")) or {}, str(path)
    )
    return _optional_string(document, "runner", str(path))
