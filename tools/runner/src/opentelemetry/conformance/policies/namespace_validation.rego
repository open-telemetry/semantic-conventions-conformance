# Undefined names in a namespace a registry uses.
#
# weaver-defaults.toml lowers weaver's `missing_*` advice, because a name no
# registry defines is usually the library's own. One under `gen_ai` or `db` is
# still reported, because semantic conventions may use the same name for
# something else later. The naming guide advises application developers not to
# use such a namespace for their company's or application's own attributes.
# This policy goes further and checks every attribute, metric and event.
# https://opentelemetry.io/docs/specs/semconv/general/naming/#recommendations-for-application-developers
#
# Weaver's built-in `extends_namespace` advice says the same about attributes,
# but the runner's policies are loaded instead of the built-in ones.

package live_check_advice

import rego.v1

deny contains _otel_namespace_finding(
	input.sample.attribute.name,
	{"attribute_key": input.sample.attribute.name},
) if {
	input.sample.attribute
	input.registry_attribute == null
}

deny contains _otel_namespace_finding(input.sample.metric.name, {}) if {
	input.sample.metric
	input.registry_group == null
}

deny contains _otel_namespace_finding(input.sample.log.event_name, {}) if {
	input.sample.log
	input.registry_group == null
}

# ─── Helpers ────────────────────────────────────────────────────────────────

# Undefined, so no finding, when no registry has an attribute in the namespace.
# Weaver fills in the signal.
_otel_namespace_finding(name, context) := {
	"id": "extends_namespace",
	"level": "violation",
	"context": object.union(context, {"namespace": namespace}),
	"message": sprintf(
		"'%v' is in the '%v' namespace, but the registry doesn't define it.",
		[name, namespace],
	),
} if {
	contains(name, ".")
	namespace := split(name, ".")[0]
	data.namespaces_to_check_set[namespace]
}
