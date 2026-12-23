# GenAI span checks beyond what weaver's registry-driven checks enforce.
#
# Which registry definition a span follows comes from `data["span-types"]`,
# resolved by the runner (`_coverage.span_types`): per operation and span
# kind, the candidate definitions, most specific refinement first, each with
# its span name templates and the attributes expected on it. The first
# candidate that applies is the one checked.
#
# Expected attributes are the required ones and the recommended ones that are
# always available. "Set when known" attributes (sampling parameters,
# provider-side caches, streaming-only fields) are left out: they depend on
# the request and would be noisy. Required attributes are also flagged by
# weaver; listing them here gives them a stable advice id.
#
# Span status and `error.type` are checked by the runner's own policies.

package live_check_advice

import rego.v1

_span := input.sample.span

_attrs := _span.attributes_by_key

_op := _attrs["gen_ai.operation.name"]

_operation := data["span-types"].operations[_op]

# MCP spans can carry GenAI compatibility attributes for tool calls, but their
# shape and name are governed by the MCP span conventions.
_is_mcp_span if {
	"mcp.method.name" in object.keys(_attrs)
	data["span-types"].protocols["mcp.method.name"][_span.kind]
}

# An operation with a single span kind is checked against it whatever the span
# kind; a wrong kind is reported separately.
_candidates := _operation[_span.kind]

_candidates := cands if {
	not _operation[_span.kind]
	count(_operation) == 1
	some cands in _operation
}

_applies(candidate) if not candidate.match

_applies(candidate) if {
	some attr in candidate.match.any_present
	attr in object.keys(_attrs)
}

_applies(candidate) if {
	_attrs["gen_ai.provider.name"] == candidate.match.provider
}

_applicable := applicable if {
	not _is_mcp_span
	applicable := [c | some c in _candidates; _applies(c)]
}

_definition := _applicable[0]

# ─── Span name (violation) ──────────────────────────────────────────────────
#
# The first template whose attributes are all set to non-empty strings gives a
# definition's expected name. When an ambiguous refinement is selected (a span
# carrying `gen_ai.skill.name` may load a skill or run a command), the names of
# the other definitions that apply are accepted too. No template applying
# means no check.

_template_applies(template) if {
	every attr in template.attributes {
		is_string(_attrs[attr])
		_attrs[attr] != ""
	}
}

_render(template) := concat("", [_part(p) | some p in template.parts])

_part(p) := p.value if p.type == "literal"

_part(p) := _attrs[p.attribute] if p.type == "attribute"

_template_for(definition) := applicable[0] if {
	applicable := [t | some t in definition.name; _template_applies(t)]
}

_expected_name := _render(_template_for(_definition))

_accepted_names contains _expected_name

_accepted_names contains _render(_template_for(c)) if {
	_definition.match.ambiguous
	some c in _applicable
}

# Built with concat: weaver's sprintf eats the space after a verb, so
# `%v %v` renders as `<a><b>`.
deny contains _genai_finding(
	"genai_span_name_format",
	{
		"operation": _op,
		"template": _template_for(_definition).pattern,
		"expected_form": _expected_name,
	},
	concat("", [_op, " span name should be '", _expected_name, "', got '", _span.name, "'"]),
) if {
	not _span.name in _accepted_names
}

# ─── Expected attributes (violation) ────────────────────────────────────────

# Full-response cache hits skip the model. Prompt caching still incurs usage.
_cached_usage(attr) if {
	startswith(attr, "gen_ai.usage.")
	_span.kind == "client"
	_attrs["gen_ai.response.cached"] == true
	_op in {"chat", "generate_content", "text_completion", "complete_text", "embeddings", "embed"}
}

deny contains _genai_finding(
	"genai_expected_attribute_missing",
	{"operation": _op, "missing_attribute": attr},
	sprintf("Span '%v' (operation '%v') is missing expected attribute '%v'", [_span.name, _op, attr]),
) if {
	some attr in _definition.expected
	not attr in object.keys(_attrs)
	not _cached_usage(attr)
}

# ─── Span kind (violation) ──────────────────────────────────────────────────

deny contains _genai_finding(
	"genai_span_kind_unexpected",
	{"operation": _op, "kind": _span.kind},
	sprintf("Span '%v' (operation '%v') has kind '%v'; semconv expects one of %v", [_span.name, _op, _span.kind, expected]),
) if {
	not _is_mcp_span
	_op in data["coverage-model"].enums["gen_ai.operation.name"]
	not _operation[_span.kind]
	expected := sort(object.keys(_operation))
}

# ─── Unknown gen_ai.operation.name (violation) ──────────────────────────────
#
# Weaver reports an unknown enum value as information only.

deny contains _genai_finding(
	"genai_operation_name_unknown",
	{"operation": _op},
	sprintf("Span '%v' has gen_ai.operation.name='%v' which is not a documented enum value", [_span.name, _op]),
) if {
	op := _op
	not op in data["coverage-model"].enums["gen_ai.operation.name"]
}

# PolicyFinding format per
# https://github.com/open-telemetry/weaver/blob/main/crates/weaver_live_check/README.md#policyfinding
_genai_finding(id, context, message) := {
	"id": id,
	"level": "violation",
	"signal_type": "span",
	"signal_name": _span.name,
	"context": context,
	"message": message,
}
