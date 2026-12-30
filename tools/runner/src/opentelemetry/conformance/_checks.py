# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Scenario expectations vs. the weaver live-check report.

Every check returns failure strings instead of raising, and none of them
short-circuit: one run reports every problem it found.
"""

from __future__ import annotations

import copy
import re
from dataclasses import dataclass, field
from ipaddress import ip_address
from typing import TYPE_CHECKING, Hashable, Iterator, Mapping, Sequence, cast

from ._report import carried_attributes
from ._spans import span_kind
from ._spec import (
    AttributeMatcher,
    ExpectedViolation,
    ScenarioSpec,
    SpanExpectation,
    SpecError,
)

if TYPE_CHECKING:
    from opentelemetry.test.weaver_live_check import LiveCheckReport


@dataclass(frozen=True)
class ObservedSpan:
    name: str
    kind: str
    attributes: Mapping[str, object]
    emitted_attributes: Mapping[str, object] | None = None


def observed_spans(report: LiveCheckReport) -> list[ObservedSpan]:
    """One entry per span sample in the report.

    Attributes weaver rejected are dropped, so an expectation cannot pass on a
    value live-check refused — the same rule the coverage reduction applies.
    """
    return [
        ObservedSpan(
            name=entry["span"].get("name", ""),
            kind=entry["span"].get("kind", ""),
            attributes=carried_attributes(
                cast("Mapping[str, object]", entry["span"])
            ),
            emitted_attributes=carried_attributes(
                cast("Mapping[str, object]", entry["span"]),
                include_rejected=True,
            ),
        )
        for entry in report["samples"]
        if "span" in entry
    ]


def _seen(statistics: Mapping[str, object], *keys: str) -> set[str]:
    """The names weaver counted at least once under any of ``keys``."""
    counted: set[str] = set()
    for key in keys:
        counts = statistics.get(key)
        if not isinstance(counts, Mapping):
            continue
        counted |= {
            str(name)
            for name, count in cast("Mapping[object, object]", counts).items()
            if count
        }
    return counted


def seen_metrics(statistics: Mapping[str, object]) -> set[str]:
    """Every metric name the run produced, registry or not."""
    return _seen(
        statistics, "seen_registry_metrics", "seen_non_registry_metrics"
    )


def seen_events(statistics: Mapping[str, object]) -> set[str]:
    """Every event name the run produced, registry or not."""
    return _seen(
        statistics, "seen_registry_events", "seen_non_registry_events"
    )


def _seen_expected_names(
    statistics: Mapping[str, object],
    *,
    expected: set[str],
    registry_key: str,
    non_registry_key: str,
) -> set[str]:
    """Registry signals plus declared non-registry signals.

    Weaver reports undeclared non-registry signals as findings. Leaving them
    to that check lets a language config filter SDK-owned telemetry without
    hiding it from the report.
    """
    return _seen(statistics, registry_key) | (
        expected & _seen(statistics, non_registry_key)
    )


@dataclass(frozen=True)
class Findings:
    """Two kinds of problem, kept apart because callers weigh them apart.

    ``failures`` mean the scenario didn't do its job. ``violations`` mean it
    did, and what it produced departs from the conventions — a result a caller
    may want to record rather than fail on.
    """

    failures: list[str]
    violations: list[str]
    contract_checks: list[dict[str, object]] = field(
        default_factory=list[dict[str, object]]
    )

    def all(self) -> list[str]:
        return [*self.failures, *self.violations]


def check(
    spec: ScenarioSpec,
    report: LiveCheckReport,
    *,
    variables: Mapping[str, str] | None = None,
    mock_server_checks: tuple[SpanExpectation, ...] = (),
) -> Findings:
    """Return every way the report fails to match the scenario spec."""
    statistics = report["statistics"]
    spans = observed_spans(report)
    failures = [] if spec.spans is None else _check_spans(spec, spans)
    contract_checks = [
        *_semantic_checks(spec, spans, variables, mock_server_checks),
        *_undeclared_spans(spec, spans, variables),
    ]
    for kind, expected in (("metric", spec.metrics), ("event", spec.events)):
        if expected is None:
            continue
        seen = _seen_expected_names(
            statistics,
            expected=set(expected),
            registry_key=f"seen_registry_{kind}s",
            non_registry_key=f"seen_non_registry_{kind}s",
        )
        failures += _check_names(kind, expected=set(expected), seen=seen)
        contract_checks += _undeclared_names(spec, kind, seen - set(expected))
    return Findings(
        failures=failures,
        violations=_check_violations(spec, report, additional=contract_checks),
        contract_checks=contract_checks,
    )


def _semantic_checks(
    spec: ScenarioSpec,
    spans: Sequence[ObservedSpan],
    variables: Mapping[str, str] | None = None,
    mock_server_checks: tuple[SpanExpectation, ...] = (),
) -> list[dict[str, object]]:
    """Attribute requirements the contract opts into conformance reporting."""
    advice: list[dict[str, object]] = []
    expectations = spec.spans or ()
    if variables and variables.get("MOCK_SERVER_IP"):
        expectations += mock_server_checks
    for expectation in expectations:
        matched = [span for span in spans if selects(expectation, span)]
        if not matched:
            continue
        for attribute, matcher in expectation.semantic_conventions.items():
            groups = (
                [matched]
                if matcher.distinct is not None
                else [[span] for span in matched]
            )
            for group in groups:
                if matcher.optional:
                    group = [
                        span
                        for span in group
                        if attribute
                        in (
                            span.emitted_attributes
                            if span.emitted_attributes is not None
                            else span.attributes
                        )
                    ]
                    if not group:
                        continue
                failure = _check_attribute(
                    group,
                    attribute,
                    matcher,
                    strict_types=True,
                    mock_server_ip=(variables or {}).get("MOCK_SERVER_IP"),
                )
                if failure is None:
                    continue
                for name in sorted(
                    {
                        _stable_name(span.name, span.attributes, variables)
                        for span in group
                    }
                ):
                    finding: dict[str, object] = {
                        "id": "contract_attribute_mismatch",
                        "level": "violation",
                        "message": failure,
                        "context": {
                            "attribute_key": attribute,
                            "scenario": spec.name,
                            "match": expectation.match.as_dict(),
                        },
                        "signal_type": "span",
                        "signal_name": name,
                    }
                    # Spans sharing a name and a failure are one finding.
                    if finding not in advice:
                        advice.append(finding)
    return advice


def stable_signal_names(
    report: Mapping[str, object], variables: Mapping[str, str] | None
) -> dict[str, object]:
    """A copy of the report with span advice named as runner findings are.

    A finding about a span names it, and a span name can carry a runtime
    endpoint's port, which changes every run. Renaming Weaver's advice the
    same way as the runner's keeps both stable in ``data.json``, including a
    policy message that quotes the span name. The span samples themselves
    keep the name they were emitted with.
    """
    renamed = copy.deepcopy(dict(report))
    samples = renamed.get("samples")
    for entry in cast(
        "list[object]", samples if isinstance(samples, list) else []
    ):
        span = (
            cast("dict[str, object]", entry).get("span")
            if isinstance(entry, dict)
            else None
        )
        if not isinstance(span, dict):
            continue
        span = cast("dict[str, object]", span)
        name = str(span.get("name") or "")
        stable = _stable_name(name, carried_attributes(span), variables)
        if stable == name:
            continue
        # The name ends in the port, so a longer number is another port.
        embedded = re.compile(re.escape(name) + r"(?!\d)")
        for advice in _advice(span):
            if (
                advice.get("signal_type") == "span"
                and advice.get("signal_name") == name
            ):
                advice["signal_name"] = stable
                message = advice.get("message")
                if isinstance(message, str):
                    advice["message"] = embedded.sub(lambda _: stable, message)
    return renamed


def _advice(document: object) -> Iterator[dict[str, object]]:
    """Every piece of advice anywhere under ``document``."""
    if isinstance(document, dict):
        owner = cast("dict[str, object]", document)
        result = owner.get("live_check_result")
        if isinstance(result, dict):
            entries = cast("dict[str, object]", result).get("all_advice")
            if isinstance(entries, list):
                for entry in cast("list[object]", entries):
                    if isinstance(entry, dict):
                        yield cast("dict[str, object]", entry)
        for value in owner.values():
            yield from _advice(value)
    elif isinstance(document, list):
        for item in cast("list[object]", document):
            yield from _advice(item)


def _stable_name(
    name: str,
    attributes: Mapping[str, object],
    variables: Mapping[str, str] | None,
) -> str:
    """Keep the name, with a declared runtime endpoint's port as its variable.

    Both endpoint attributes must confirm the exact injected host and port.
    Other numbers, endpoints and meaningful operation names stay unchanged.
    """
    for key, port in sorted((variables or {}).items()):
        if not key.endswith("_PORT") or not port.isdecimal():
            continue
        host = (variables or {}).get(key.removesuffix("_PORT") + "_HOST")
        if (
            not host
            or attributes.get("server.address") != host
            or str(attributes.get("server.port")) != port
        ):
            continue
        if name.endswith(f" {host}:{port}"):
            return name[: -len(port)] + "${" + key + "}"
    return name


def selects(expectation: SpanExpectation, span: ObservedSpan) -> bool:
    return expectation.match.selects(span.name, span.kind, span.attributes)


def _undeclared_spans(
    spec: ScenarioSpec,
    spans: Sequence[ObservedSpan],
    variables: Mapping[str, str] | None = None,
) -> list[dict[str, object]]:
    """Spans no expectation selects, once a scenario asserts a count.

    Instrumentations emit spans a shared contract doesn't describe, such as a
    connection span, so these are recorded rather than failing the run.
    """
    expectations = spec.spans or ()
    if not any(expectation.count is not None for expectation in expectations):
        return []

    advice: list[dict[str, object]] = []
    for span in spans:
        if any(selects(expectation, span) for expectation in expectations):
            continue
        name = _stable_name(span.name, span.attributes, variables)
        kind = span_kind(span.kind)
        finding: dict[str, object] = {
            "id": "contract_undeclared_span",
            "level": "violation",
            "message": f"{kind} span '{name}' is not declared",
            "context": {
                "scenario": spec.name,
                "kind": kind,
                "name": name,
            },
            "signal_type": "span",
            "signal_name": name,
        }
        if finding not in advice:
            advice.append(finding)
    return advice


def _check_spans(
    spec: ScenarioSpec, spans: Sequence[ObservedSpan]
) -> list[str]:
    """Check each declared expectation's count and hard attributes."""
    failures: list[str] = []
    for expectation in spec.spans or ():
        if expectation.count is None:
            continue

        matched = [span for span in spans if selects(expectation, span)]
        if len(matched) != expectation.count:
            failures.append(
                f"{spec.display_name}: expected {expectation.count} span(s) matching "
                f"{expectation.describe()}, saw {len(matched)}"
            )
        for attribute, matcher in expectation.attributes.items():
            failure = _check_attribute(matched, attribute, matcher)
            if failure:
                failures.append(
                    f"{spec.display_name}: {expectation.describe()}: {failure}"
                )
    return failures


def _check_attribute(
    spans: Sequence[ObservedSpan],
    attribute: str,
    matcher: AttributeMatcher,
    *,
    strict_types: bool = False,
    mock_server_ip: str | None = None,
) -> str | None:
    present = [span for span in spans if attribute in span.attributes]
    values = [span.attributes[attribute] for span in present]

    if matcher.present is not None:
        if matcher.present and len(present) != len(spans):
            return f"{attribute} expected on every span, set on {len(present)}/{len(spans)}"
        if not matcher.present and present:
            return f"{attribute} expected on no span, set on {len(present)}/{len(spans)}"
        return None

    if matcher.distinct is not None:
        distinct = {
            (type(value).__name__, _hashable(value))
            if strict_types
            else _hashable(value)
            for value in values
        }
        if len(distinct) != matcher.distinct:
            return (
                f"{attribute} expected {matcher.distinct} distinct values, "
                f"saw {len(distinct)}: {sorted(map(repr, distinct))}"
            )
        return None

    expected = matcher.equals
    if strict_types and expected == "${MOCK_SERVER_IP}":
        if mock_server_ip is None:
            raise SpecError(
                "${MOCK_SERVER_IP} requires server.host: localhost"
            )
        expected = mock_server_ip
        values = [_canonical_ip(value) for value in values]

    mismatched = [
        value
        for value in values
        if not (
            _typed_equal(value, expected)
            if strict_types
            else value == expected
        )
    ]
    if mismatched or len(present) != len(spans):
        return (
            f"{attribute} expected {expected!r} on every span, saw "
            f"[{', '.join(_shown(span, attribute) for span in spans)}]"
        )
    return None


def _canonical_ip(value: object) -> object:
    """A Java client can spell ::1 as 0:0:0:0:0:0:0:1."""
    if isinstance(value, str):
        try:
            return str(ip_address(value))
        except ValueError:
            pass
    return value


def _shown(span: ObservedSpan, attribute: str) -> str:
    """The span's value, saying so when weaver rejected it.

    A rejected value doesn't count, but showing it as ``None`` would read as
    if the span never set the attribute.
    """
    if attribute in span.attributes:
        return repr(span.attributes[attribute])
    emitted = span.emitted_attributes or {}
    if attribute in emitted:
        return f"{emitted[attribute]!r} (rejected by Weaver)"
    return repr(None)


def _typed_equal(value: object, expected: object) -> bool:
    if type(value) is not type(expected):
        return False
    if isinstance(value, list) and isinstance(expected, list):
        left = cast("list[object]", value)
        right = cast("list[object]", expected)
        return len(left) == len(right) and all(
            _typed_equal(a, b) for a, b in zip(left, right)
        )
    return value == expected


def _hashable(value: object) -> object:
    """Attribute values may be lists; key those by their repr so they set."""
    return value if isinstance(value, Hashable) else repr(value)


def _check_names(
    kind: str, *, expected: set[str], seen: set[str]
) -> list[str]:
    """Every declared name must be emitted."""
    if missing := expected - seen:
        return [
            f"expected {kind}s {sorted(missing)} but they were not emitted"
        ]
    return []


def _undeclared_names(
    spec: ScenarioSpec, kind: str, extra: set[str]
) -> list[dict[str, object]]:
    """Emitted names a declared list leaves out, recorded rather than failing."""
    return [
        {
            "id": f"contract_undeclared_{kind}",
            "level": "violation",
            "message": f"{kind} '{name}' is not declared",
            "context": {"scenario": spec.name, "name": name},
            "signal_type": "log" if kind == "event" else kind,
            "signal_name": name,
        }
        for name in sorted(extra)
    ]


def _matches(
    violation: Mapping[str, object], expected: ExpectedViolation
) -> bool:
    if violation.get("id") != expected.id:
        return False
    if expected.context is None:  # declared without one: any context matches
        return True
    return (violation.get("context") or {}) == dict(expected.context)


def _check_violations(
    spec: ScenarioSpec,
    report: LiveCheckReport,
    *,
    additional: Sequence[Mapping[str, object]] = (),
) -> list[str]:
    violations: list[Mapping[str, object]] = [*report.violations, *additional]
    expected = spec.expected_violations
    accepted = expected + spec.inherited_violations

    failures = sorted(
        _describe(violation)
        for violation in violations
        if not any(_matches(violation, e) for e in accepted)
    )
    # Only the scenario's own must still be reported; inherited ones only
    # suppress, since not every scenario reaches a package-wide gap.
    failures += sorted(
        f"{e.describe()} is no longer reported, remove it ({e.reason})"
        for e in expected
        if not any(_matches(violation, e) for violation in violations)
    )
    return failures


def _describe(violation: Mapping[str, object]) -> str:
    """One line: the advice id, and what weaver said about it.

    Not the context — weaver's message already spells out what is in it.
    """
    message = str(violation.get("message") or "").strip().rstrip(".")
    return f"[{violation.get('id')}] {message}".rstrip()
