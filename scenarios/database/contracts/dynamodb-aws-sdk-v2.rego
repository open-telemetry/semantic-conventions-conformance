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
	_dynamodb_span(input.sample.span)
	operation := _otel_attr_value(input.sample.span, "rpc.method")
	is_string(operation)
	input.sample.span.name != concat(".", ["DynamoDB", operation])
}

_dynamodb_span(span) if {
	_otel_attr_value(span, "db.system.name") == "aws.dynamodb"
}

_dynamodb_span(span) if {
	_otel_attr_value(span, "rpc.system") == "aws-api"
	lower(_otel_attr_value(span, "rpc.service")) == "dynamodb"
}
