# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""A run's weaver reports, read as "what each signal carried".

One :class:`Observed` over every report in a directory: per span type, per
metric and per event, the attribute names the run carried on it at least once.
An attribute missing where the registry requires it is a weaver violation, not
a coverage gap. To place undefined names, we also keep which attribute names
occurred together on spans with the same candidate types.

A span becomes a span *type* through a ``classify`` callable — the registry
declares what a type carries but not how to recognise one, so that knowledge
belongs to the conventions, not here. Spans it knows no type for are kept
together, as :data:`UNCLASSIFIED`.

Alongside what a run carried, what weaver found wrong with it: the violations
the reports hold, deduplicated on what they say and on the signal they say it
about. A coverage file records the gap, not how many times a run tripped over
it — but the same gap on two different spans is two gaps, because an
implementation can fix one and not the other.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Callable, Iterable, Iterator, Mapping, cast

if TYPE_CHECKING:
    from ._spec import PackageSpec, ScenarioSpec

# A span's name, kind and attributes → the registry span types it belongs to.
ClassifySpan = Callable[[str, str, Mapping[str, object]], "set[str]"]

_Json = Mapping[str, object]
Carried = dict[str, "set[str]"]
_SpanShape = tuple[frozenset[str], frozenset[str]]


# The weaver advice level a coverage file records as a finding.
_RECORDED_LEVEL = "violation"

# The key for spans that match no span type. Semantic conventions don't allow a
# space in a name, so no registry span type can be called this.
UNCLASSIFIED = "unclassified spans"


@dataclass(frozen=True)
class Finding:
    """One thing weaver said about one signal, however often it said it.

    ``context`` is kept serialised so two findings with the same message about
    different attributes stay apart, and so a finding is hashable.

    ``signal_type`` and ``signal_name`` are what weaver stamps on every piece
    of advice — the ``span``, ``metric`` or ``log`` it was checking, an event
    being a log record. Advice about an attribute carries the signal that held
    it, so a finding says where to go and look.
    """

    id: str
    message: str
    context: str
    signal_type: str = ""
    signal_name: str = ""

    def sort_key(self) -> tuple[str, str, str, str, str]:
        return (
            self.signal_type,
            self.signal_name,
            self.message,
            self.id,
            self.context,
        )

    def as_dict(self) -> dict[str, object]:
        """The finding as a coverage file records it.

        A key weaver reported nothing for is left out rather than committed as
        a null: a resource-level finding names no signal.
        """
        recorded: dict[str, object] = {"id": self.id, "message": self.message}
        if self.signal_type:
            recorded["signal_type"] = self.signal_type
        if self.signal_name:
            recorded["signal_name"] = self.signal_name
        context = cast("object", json.loads(self.context))
        if context is not None:
            recorded["context"] = context
        return recorded


@dataclass
class Observed:
    """Every signal a run produced, keyed by span type, metric or event name."""

    spans: Carried = field(default_factory=dict[str, "set[str]"])
    metrics: Carried = field(default_factory=dict[str, "set[str]"])
    events: Carried = field(default_factory=dict[str, "set[str]"])
    findings: "set[Finding]" = field(default_factory=set["Finding"])
    resources: set[str] = field(default_factory=set[str])
    # The attributes, metrics and events among them that no registry defines.
    undefined_attributes: set[str] = field(default_factory=set[str])
    undefined_metrics: set[str] = field(default_factory=set[str])
    undefined_events: set[str] = field(default_factory=set[str])
    span_shapes: set[_SpanShape] = field(default_factory=set[_SpanShape])


def _all_advice(document: object) -> Iterator[_Json]:
    """Every piece of advice anywhere in a report.

    Weaver attaches advice to whatever it checked — a span, an attribute, a
    resource — so the report is walked rather than read at known keys.
    """
    if isinstance(document, dict):
        owner = cast(_Json, document)
        result = _mapping(owner.get("live_check_result"))
        yield from map(_mapping, _list(result.get("all_advice")))
        for value in owner.values():
            yield from _all_advice(value)
    elif isinstance(document, list):
        for item in cast("list[object]", document):
            yield from _all_advice(item)


def collect_findings(document: object) -> set[Finding]:
    """Every violation anywhere in a report."""
    return {
        Finding(
            id=str(advice.get("id") or ""),
            message=str(advice.get("message") or ""),
            context=json.dumps(
                cast("object", advice.get("context")), sort_keys=True
            ),
            signal_type=str(advice.get("signal_type") or ""),
            signal_name=str(advice.get("signal_name") or ""),
        )
        for advice in _all_advice(document)
        if advice.get("level") == _RECORDED_LEVEL
    }


def _undefined_attribute(advice: _Json) -> str | None:
    if advice.get("id") == "missing_attribute":
        key = _mapping(advice.get("context")).get("attribute_key")
        if isinstance(key, str):
            return key
    return None


def _undefined_attributes(document: object) -> set[str]:
    return {
        key
        for advice in _all_advice(document)
        if (key := _undefined_attribute(advice))
    }


def _collect_undefined(observed: Observed, document: _Json) -> None:
    """The same name can be registered for one kind and missing for another."""
    for advice in _all_advice(document):
        if key := _undefined_attribute(advice):
            observed.undefined_attributes.add(key)
        elif isinstance(name := advice.get("signal_name"), str):
            if advice.get("id") == "missing_metric":
                observed.undefined_metrics.add(name)
            elif advice.get("id") == "missing_event":
                observed.undefined_events.add(name)


def finding_list(findings: Iterable[Finding]) -> list[dict[str, object]]:
    """Findings as a coverage file records them, in a stable committed order."""
    return [
        finding.as_dict() for finding in sorted(findings, key=Finding.sort_key)
    ]


def read(
    report_dir: Path,
    classify: ClassifySpan,
    spec: PackageSpec | None = None,
) -> Observed:
    """Read every weaver report under ``report_dir`` into one :class:`Observed`."""
    observed = Observed()
    counted: dict[str, set[str]] = {}

    for path in sorted(report_dir.glob("**/*.json")):
        scenario_spec = spec.scenarios.get(path.stem) if spec else None
        if spec is not None and scenario_spec is None:
            continue
        report = cast("object", json.loads(path.read_text(encoding="utf-8")))
        if not isinstance(report, dict):
            continue
        document = cast(_Json, report)
        _merge_counted(counted, _mapping(document.get("statistics")))
        observed.findings |= collect_findings(document)
        _collect_undefined(observed, document)
        for sample in _list(document.get("samples")):
            _read_sample(observed, sample, classify, scenario_spec)

    # Weaver counts signals it kept no sample of. Record those too, carrying
    # nothing — there is nothing to read attributes off.
    for key, signals in (
        ("seen_registry_metrics", observed.metrics),
        ("seen_registry_events", observed.events),
    ):
        for name in counted.get(key, set()):
            signals.setdefault(name, set())

    return observed


_COUNT_KEYS = ("seen_registry_metrics", "seen_registry_events")


def _merge_counted(into: dict[str, set[str]], statistics: _Json) -> None:
    """Merge the signal names one report saw at least once.

    A directory holds one report per scenario, so the run saw a signal if any
    scenario did.
    """
    for key in _COUNT_KEYS:
        merged = into.setdefault(key, set())
        for name, count in _mapping(statistics.get(key)).items():
            if isinstance(count, int) and count > 0:
                merged.add(name)


def _read_sample(
    observed: Observed,
    sample: object,
    classify: ClassifySpan,
    scenario_spec: ScenarioSpec | None = None,
) -> None:
    if not isinstance(sample, dict):
        return
    entry = cast(_Json, sample)

    resource = _mapping(entry.get("resource"))
    if resource:
        observed.resources.update(carried_attributes(resource))

    span = _mapping(entry.get("span"))
    if span:
        name = str(span.get("name", ""))
        kind = str(span.get("kind", ""))
        attributes = carried_attributes(span)
        # Weaver reports an undefined attribute on a span's event or link as the
        # span's.
        names = set(attributes) | _undefined_attributes(span)

        span_types = None
        if scenario_spec and scenario_spec.spans:
            for expectation in scenario_spec.spans:
                match = expectation.match
                if match.type is not None and match.selects(
                    name, kind, attributes
                ):
                    span_types = {match.type}
                    break

        if span_types is None:
            span_types = classify(name, kind, attributes)

        observed.span_shapes.add((frozenset(span_types), frozenset(names)))
        for span_type in span_types or {UNCLASSIFIED}:
            observed.spans.setdefault(span_type, set()).update(names)

    metric = _mapping(entry.get("metric"))
    if metric.get("name"):
        # A data point's exemplars can hold undefined names too.
        observed.metrics.setdefault(str(metric["name"]), set()).update(
            _data_point_attributes(metric)
            | _undefined_attributes(metric.get("data_points"))
        )

    log = _mapping(entry.get("log"))
    if log.get("event_name"):
        observed.events.setdefault(str(log["event_name"]), set()).update(
            carried_attributes(log)
        )


def _data_point_attributes(metric: _Json) -> set[str]:
    """Every attribute name across a metric's data points.

    A metric's attributes are per data point, and a run's points differ by
    exactly the dimensions being recorded, so the union is what it carried.
    """
    return {
        name
        for point in _list(metric.get("data_points"))
        for name in carried_attributes(_mapping(point))
    }


def carried_attributes(
    owner: _Json, *, include_rejected: bool = False
) -> dict[str, object]:
    """The owner's attributes by name, dropping rejected values by default."""
    attributes: dict[str, object] = {}
    for record in _list(owner.get("attributes")):
        attribute = _mapping(record)
        name = attribute.get("name")
        if (
            isinstance(name, str)
            and name
            and (include_rejected or _counts_as_present(attribute))
        ):
            attributes[name] = attribute.get("value")
    return attributes


def _counts_as_present(attribute: _Json) -> bool:
    """An attribute whose value weaver rejected didn't really arrive.

    A ``type_mismatch`` means the name is there but holding something the
    registry doesn't allow — recording it as coverage would claim conformance
    the run didn't have.
    """
    result = _mapping(attribute.get("live_check_result"))
    return not any(
        _mapping(advice).get("id") == "type_mismatch"
        for advice in _list(result.get("all_advice"))
    )


def _mapping(value: object) -> _Json:
    """A JSON object, or an empty one — reports are read defensively."""
    return cast(_Json, value) if isinstance(value, dict) else {}


def _list(value: object) -> list[object]:
    return cast("list[object]", value) if isinstance(value, list) else []
