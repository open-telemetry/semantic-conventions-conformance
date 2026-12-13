package live_check_advice

import rego.v1

deny contains _otel_span_finding(
	"dynamodb_span_name_format",
	"violation",
	input.sample.span,
	{"operation": operation},
	sprintf("DynamoDB span '%v' must be named 'DynamoDB.%v'.", [input.sample.span.name, operation]),
) if {
	input.sample.span.kind == "client"
	_otel_attr_value(input.sample.span, "rpc.system") == "aws-api"
	lower(_otel_attr_value(input.sample.span, "rpc.service")) == "dynamodb"
	operation := _otel_attr_value(input.sample.span, "rpc.method")
	is_string(operation)
	input.sample.span.name != concat(".", ["DynamoDB", operation])
}
