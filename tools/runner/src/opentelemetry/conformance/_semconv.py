# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""The registry-shaped reduction of a run: what each signal carried.

The default reduction in :mod:`._coverage` keys spans by what a scenario
*declares*, which is all it can do without knowing the conventions. This one
reads the registry: every span is classified into a registry span type, and
the data file records, per type, which of that type's declared attributes were
present, including fields declared by its refinements. Refinement applicability
is not inferred from those fields. Same for every metric the registry declares;
events keep their own declared attributes. Names no registry defines are listed
beside them, on the signal that carried them. Spans of no declared type, or
with none of its attributes, share one entry, which lists only those names.

A domain supplies two things — a resolved coverage model and a way to
recognise its span types — and gets a ``build_data`` back.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, Mapping

from ._report import (
    UNCLASSIFIED,
    ClassifySpan,
    Observed,
    finding_list,
    read,
)

if TYPE_CHECKING:
    from ._spec import PackageSpec

BuildData = Callable[[Path, "PackageSpec"], object]


def semconv_coverage(
    classify: ClassifySpan, coverage_model: Callable[[], Mapping[str, Any]]
) -> BuildData:
    """A ``build_data`` reducing a run the way its registry reads it.

    ``coverage_model`` is a callable so a session can be built before the
    registry it needs has been fetched.
    """

    def build(report_dir: Path, spec: PackageSpec) -> object:
        if not report_dir.is_dir():
            raise RuntimeError(
                f"no weaver reports to reduce under {report_dir} — the run "
                "produced nothing to record"
            )
        return _reduce(read(report_dir, classify, spec), coverage_model())

    return build


def _reduce(observed: Observed, model: Mapping[str, Any]) -> dict[str, object]:
    """A parsed run, reduced to the committed data-file shape.

    Every key is always there, empty or not: a run that emitted no metrics has
    to read back as that, and a signal an implementation stops emitting should
    show up as an empty object rather than a vanishing key.
    """
    return {
        "spans": _spans(observed, model.get("spans", {})),
        "events": _signals(
            observed.events,
            model.get("events", {}),
            observed.undefined_attributes,
            observed.undefined_events,
        ),
        "metrics": _signals(
            observed.metrics,
            model.get("metrics", {}),
            observed.undefined_attributes,
            observed.undefined_metrics,
        ),
        "entities": _entities(observed.resources, model.get("entities", {})),
        "findings": finding_list(observed.findings),
    }


def _spans(
    observed: Observed, declared: Mapping[str, Any]
) -> dict[str, list[str]]:
    """Which of each declared span type's attributes the run carried.

    Every other span goes into the one entry for spans of no type, which lists
    only the names no registry defines.
    """
    attributes = {
        name: _attributes(definition) for name, definition in declared.items()
    }
    # A run supplied as unions alone has one set of names per type.
    shapes = observed.span_shapes or {
        (frozenset({name}), frozenset(names))
        for name, names in observed.spans.items()
    }
    recorded: dict[str, set[str]] = {}
    for candidates, names in shapes:
        undefined = names & observed.undefined_attributes
        matched = False
        for candidate in candidates:
            if candidate not in attributes:
                continue
            covered = names & attributes[candidate]
            if covered:
                recorded.setdefault(candidate, set()).update(covered, undefined)
                matched = True
        if not matched and undefined:
            recorded.setdefault(UNCLASSIFIED, set()).update(undefined)
    return {key: sorted(value) for key, value in sorted(recorded.items())}


def _attributes(definition: Mapping[str, Any]) -> set[str]:
    attributes = set(definition["attributes"])
    for refinement in definition.get("refinements", {}).values():
        attributes.update(refinement["attributes"])
    return attributes


def _signals(
    observed: Mapping[str, "set[str]"],
    declared: Mapping[str, Any],
    undefined_attributes: "set[str]",
    undefined_signals: "set[str] | frozenset[str]" = frozenset(),
) -> dict[str, list[str]]:
    """Which of each declared signal's attributes the run carried.

    The ones no registry defines are listed too, and so is a metric or event
    none defines, with everything it carried. The report scores neither.
    """
    recorded: dict[str, list[str]] = {}
    for name, carried in sorted(observed.items()):
        if name not in declared:
            if name in undefined_signals:
                recorded[name] = sorted(carried)
            continue
        attributes = _attributes(declared[name])
        recorded[name] = sorted((attributes | undefined_attributes) & carried)
    return recorded


def _entities(
    resources: set[str],
    declared: Mapping[str, Any],
) -> dict[str, dict[str, list[str]]]:
    """Which of each declared entity's identity and description attributes the run carried on its resources.

    Only entities the registry declares are recorded — anything else is not
    coverage of it. An entity is recognised by its identifying attributes; only
    when all of its declared identifying attributes are present on a resource
    are its carried attributes recorded.
    """
    recorded: dict[str, dict[str, list[str]]] = {}
    for name, entity in sorted(declared.items()):
        identity = entity.get("identity", {})
        if not identity or not set(identity).issubset(resources):
            continue
        description = entity.get("description", {})
        recorded[name] = {
            "identity": sorted(identity.keys() & resources),
            "description": sorted(description.keys() & resources),
        }
    return recorded
