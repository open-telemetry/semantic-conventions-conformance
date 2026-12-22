# Checks explicit-bucket histogram boundaries against the registry's
# `annotations.code_generation.explicit_bucket_boundaries` advisory, loaded
# through `data["coverage-model"].metrics`.
#
# Helpers are prefixed `_genai_metric_` so they do not collide with sibling
# policy files in `package live_check_advice`.

package live_check_advice

import rego.v1

_genai_metric_bounds_equal(actual, expected) if {
	count(actual) == count(expected)
	every i, bound in expected {
		actual[i] == bound
	}
}

# Built with concat and json.marshal: weaver's sprintf eats the space after a
# verb, and json.marshal renders number arrays deterministically.
deny contains _genai_metric_finding(
	"genai_histogram_bucket_boundaries",
	metric.name,
	{
		"metric": metric.name,
		"expected": expected,
		"actual": actual,
	},
	concat("", [
		"Histogram '",
		metric.name,
		"' has explicit bucket boundaries ",
		json.marshal(actual),
		"; expected ",
		json.marshal(expected),
		".",
	]),
) if {
	metric := input.sample.metric
	metric.instrument == "histogram"
	expected := data["coverage-model"].metrics[metric.name].explicit_bucket_boundaries
	is_array(expected)
	some point in metric.data_points
	actual := point.explicit_bounds
	is_array(actual)
	not _genai_metric_bounds_equal(actual, expected)
}

# PolicyFinding format per
# https://github.com/open-telemetry/weaver/blob/main/crates/weaver_live_check/README.md#policyfinding
_genai_metric_finding(id, name, context, message) := {
	"id":          id,
	"level":       "violation",
	"signal_type": "metric",
	"signal_name": name,
	"context":     context,
	"message":     message,
}
