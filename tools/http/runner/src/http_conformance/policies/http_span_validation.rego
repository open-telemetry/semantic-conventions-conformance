# HTTP span shape, beyond what weaver checks on its own.
#
# Two things the registry can't give us:
#
#   1. Which attributes an HTTP span must carry. Weaver validates each
#      attribute it *sees* against the registry, but doesn't match a span to a
#      span definition, so it never reports one as missing. The manifests
#      below are the registry's `required` levels, plus the subset of
#      `recommended` that is unconditional.
#
#   2. The span name, which isn't an attribute at all. A target in a server
#      span name is valid when it comes from a low-cardinality route. Without
#      `http.route`, the policy can report that missing evidence but can't
#      decide that the target itself is wrong.
#
# Span status and `error.type` are checked by the runner's own policies,
# loaded alongside this file.
#
# https://opentelemetry.io/docs/specs/semconv/http/http-spans/

package live_check_advice

import rego.v1

# ─── Expected attributes ────────────────────────────────────────────────────
#
# Sourced from the registry's own requirement levels — see
# `http_conformance.classify_span` for the same two span types in Python.

_http_required["server"] := {
	"http.request.method",
	"url.path",
	"url.scheme",
}

_http_required["client"] := {
	"http.request.method",
	"server.address",
	"server.port",
	"url.full",
}

# Only the Recommended attributes an instrumentation can always set. The rest
# of that level is conditional in prose the registry flattens away —
# `http.request.resend_count` exists only on a retry, `network.peer.*` only
# when the peer differs from the logical server, `user_agent.original` only
# when the client sent the header — and flagging those would blame the
# instrumentation for the request it was given.
_http_recommended["server"] := {
	"client.address",
	"network.protocol.version",
	"server.address",
}

_http_recommended["client"] := {"network.protocol.version"}

deny contains _http_span_finding(
	"required_attribute_not_present",
	"violation",
	input.sample.span,
	{"attribute_key": attr_name, "kind": kind},
	sprintf(
		"Span '%v' is missing required attribute '%v'",
		[input.sample.span.name, attr_name],
	),
) if {
	kind := _http_span_kind(input.sample.span)
	some attr_name in _http_required[kind]
	not _http_has_attr(input.sample.span, attr_name)
}

# The contract gives its query request a distinct path so this policy can
# identify that request after an instrumentation omits `url.query`.
deny contains _http_span_finding(
	"required_attribute_not_present",
	"violation",
	input.sample.span,
	{"attribute_key": "url.query", "kind": "server"},
	sprintf(
		"Span '%v' is missing conditionally required attribute 'url.query' for contract request '/users/456?fields=name&verbose=true'",
		[input.sample.span.name],
	),
) if {
	_http_span_kind(input.sample.span) == "server"
	path := _http_attr_value(input.sample.span, "url.path")
	is_string(path)
	endswith(split(path, "?")[0], "/users/456")
	not _http_has_attr(input.sample.span, "url.query")
}

deny contains _http_span_finding(
	"http_url_path_format",
	"violation",
	input.sample.span,
	{"attribute_key": "url.path", "kind": "server"},
	sprintf(
		"Server span '%v' includes a query string in 'url.path'; query strings belong in 'url.query'.",
		[input.sample.span.name],
	),
) if {
	_http_span_kind(input.sample.span) == "server"
	path := _http_attr_value(input.sample.span, "url.path")
	is_string(path)
	contains(path, "?")
}

deny contains _http_span_finding(
	"recommended_attribute_not_present",
	"violation",
	input.sample.span,
	{"attribute_key": attr_name, "kind": kind},
	sprintf(
		"Span '%v' is missing recommended attribute '%v'",
		[input.sample.span.name, attr_name],
	),
) if {
	kind := _http_span_kind(input.sample.span)
	some attr_name in _http_recommended[kind]
	not _http_has_attr(input.sample.span, attr_name)
}

# ─── Span name ──────────────────────────────────────────────────────────────

# The name semconv gives a request whose method the instrumentation doesn't
# recognise. Its span is named "HTTP" with no method appended.
_http_other_method_name := "HTTP"

# Client: `{method}`, or `{method} {url.template}` when the instrumentation
# knows the template. Never the URL — that is unbounded cardinality.
_http_client_expected_names(span) := names if {
	method := _http_expected_method(span)
	names := _http_names_from(method, _http_template(span))
}

# `{method}` is the literal "HTTP" for a method the instrumentation doesn't
# recognise.
_http_expected_method(span) := _http_other_method_name if {
	method := _http_attr_value(span, "http.request.method")
	method == "_OTHER"
}

_http_expected_method(span) := method if {
	method := _http_attr_value(span, "http.request.method")
	method != "_OTHER"
	# concat raises on a non-string, which aborts the whole advisor run rather
	# than producing one finding. A method holding a non-string is already
	# wrong; leave saying so to the registry's own type check.
	is_string(method)
}

_http_name_uses_expected_method(span) if {
	span.name == _http_expected_method(span)
}

_http_name_uses_expected_method(span) if {
	_http_name_target(span)
}

# The target is everything after the expected method token and one separating
# space. Whitespace alone is not a target.
_http_name_target(span) := target if {
	method := _http_expected_method(span)
	prefix := concat(" ", [method, ""])
	startswith(span.name, prefix)
	target := trim_prefix(span.name, prefix)
	trim_space(target) != ""
}

_http_names_from(method, suffixes) := {method} | {
	concat(" ", [method, suffix]) |
	some suffix in suffixes
	trim_space(suffix) != ""
}

_http_template(span) := {template |
	template := _http_attr_value(span, "url.template")
	is_string(template)
}

deny contains _http_span_finding(
	"http_span_name_format",
	"violation",
	input.sample.span,
	{
		"kind":            kind,
		"expected_method": expected_method,
	},
	sprintf(
		"Span '%v' should use HTTP method name '%v', either alone or followed by a non-empty target.",
		[input.sample.span.name, expected_method],
	),
) if {
	kind := _http_span_kind(input.sample.span)
	expected_method := _http_expected_method(input.sample.span)
	not _http_name_uses_expected_method(input.sample.span)
}

deny contains _http_span_finding(
	"http_span_name_format",
	"violation",
	input.sample.span,
	{
		"kind":           "server",
		"expected_route": route,
	},
	sprintf(
		"Server span '%v' uses target '%v', but 'http.route' is '%v'; the span target should match the route.",
		[input.sample.span.name, target, route],
	),
) if {
	_http_span_kind(input.sample.span) == "server"
	target := _http_name_target(input.sample.span)
	route := _http_attr_value(input.sample.span, "http.route")
	is_string(route)
	target != route
}

deny contains _http_span_finding(
	"http_span_name_format",
	"violation",
	input.sample.span,
	{
		"kind":     "client",
		"expected": expected_list,
	},
	sprintf(
		"Client span '%v' should be named one of %v; a name built from the request URL makes every request a new span name.",
		[input.sample.span.name, expected_list],
	),
) if {
	_http_span_kind(input.sample.span) == "client"
	target := _http_name_target(input.sample.span)
	expected := _http_client_expected_names(input.sample.span)
	not expected[input.sample.span.name]

	# Sorted in the body, not inline in the head: a comprehension in the head
	# can't see a variable the body binds.
	expected_list := sort([name | some name in expected])
}

# A name of the method alone says no route matched. When `http.route` is
# there, one did, and the name is meant to carry it. Anchored on the bare
# expected name rather than on a missing target, so a name the method-token
# rule already rejects isn't reported twice.
deny contains _http_span_finding(
	"http_span_name_format",
	"violation",
	input.sample.span,
	{
		"kind":           "server",
		"expected_route": route,
	},
	sprintf(
		"Server span '%v' has no target, but 'http.route' is '%v'; the span should be named '%v %v'.",
		[input.sample.span.name, route, input.sample.span.name, route],
	),
) if {
	_http_span_kind(input.sample.span) == "server"
	input.sample.span.name == _http_expected_method(input.sample.span)
	route := _http_attr_value(input.sample.span, "http.route")
	is_string(route)
	trim_space(route) != ""
}

deny contains _http_span_finding(
	"http_route_not_present",
	"violation",
	input.sample.span,
	{
		"kind":   "server",
		"target": target,
	},
	sprintf(
		"Server span '%v' uses target '%v' but lacks 'http.route', so the matched route and target cardinality cannot be verified.",
		[input.sample.span.name, target],
	),
) if {
	_http_span_kind(input.sample.span) == "server"
	target := _http_name_target(input.sample.span)
	not _http_has_attr(input.sample.span, "http.route")
}

# ─── Helpers ────────────────────────────────────────────────────────────────
#
# Prefixed `_http_`: every policy file weaver loads lands in one package, so a
# helper named the same as the runner's or another domain's would collide.

# An HTTP span, by its kind. Undefined — so no rule above fires — for a span
# that isn't HTTP, and for one whose kind the conventions don't allow, which
# weaver reports on its own.
# Normalised the same way `http_conformance.classify_span` normalises it.
# Weaver's own ingest rejects any other spelling, so this only ever lowercases
# something already lowercase — but the two sides deciding "is this an HTTP
# span" differently is the kind of drift that makes a check vanish quietly.
_http_span_kind(span) := kind if {
	span
	_http_has_attr(span, "http.request.method")
	kind := trim_prefix(lower(span.kind), "span_kind_")
	kind in {"client", "server"}
}

_http_has_attr(span, name) if {
	some attr in span.attributes
	attr.name == name
}

_http_attr_value(span, name) := value if {
	some attr in span.attributes
	attr.name == name
	value := attr.value
}

_http_span_finding(id, level, span, context, message) := {
	"id":          id,
	"level":       level,
	"signal_type": "span",
	"signal_name": span.name,
	"context":     context,
	"message":     message,
}
