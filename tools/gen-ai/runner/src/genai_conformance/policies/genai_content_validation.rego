# Validates the payload of GenAI content attributes against the semconv JSON
# schemas. The schemas ship with the semconv-genai registry
# (model/gen-ai/*.json) and are loaded into rego data by weaver's `--advice-data`
# flag, keyed by the schema file's stem (e.g. gen-ai-input-messages.json ->
# data["gen-ai-input-messages"]), so this policy references them as data
# documents rather than inlining them.
#
# Content attributes must be emitted as structured AnyValue arrays or maps. A
# JSON-encoded string is flagged as a violation and still parsed so inner
# schema and producer-side shape issues are reported in the same run.
#
# The consumer JSON schemas intentionally leave non-discriminator fields
# optional and accept unknown part types via GenericPart (for redaction and
# forward compatibility), so this policy also checks producer-side shape:
# message `parts` presence, unmapped part types, and `text` parts using a
# `text` field instead of `content`.

package live_check_advice

import rego.v1

# Content attribute name -> advice-data key (the schema file's stem).
_genai_content_schema_keys := {
	"gen_ai.input.messages":      "gen-ai-input-messages",
	"gen_ai.output.messages":     "gen-ai-output-messages",
	"gen_ai.system_instructions": "gen-ai-system-instructions",
	"gen_ai.tool.definitions":    "gen-ai-tool-definitions",
	"gen_ai.retrieval.documents": "gen-ai-retrieval-documents",
}

# Attributes whose document is an array of message objects carrying `parts`.
_content_message_attributes := {
	"gen_ai.input.messages",
	"gen_ai.output.messages",
}

# Top-level message fields that carry unmapped content when `parts` is absent
# (for example raw OpenAI/provider chat message payloads).
_content_unmapped_message_keys := {
	"content",
	"tool_calls",
	"function_call",
}

# Attribute name -> `$defs` entry whose `properties.type.not.enum` lists the
# standard part types defined by the loaded schema version.
_content_generic_part_defs := {
	"gen_ai.input.messages":      "GenericPart",
	"gen_ai.output.messages":     "GenericPart",
	"gen_ai.system_instructions": "GenericSystemInstructionPart",
}

# The sample under check, when it is a content attribute with a schema to check
# it against. Undefined (so every rule below skips the sample) when the schema
# isn't loaded for the pinned semconv version yet.
_content_sample := {"name": attr_name, "value": attr_value, "schema": data[key]} if {
	input.sample.attribute
	attr_name := input.sample.attribute.name
	attr_value := input.sample.attribute.value

	key := _genai_content_schema_keys[attr_name]
	data[key]
}

deny contains _content_finding(
	sample.name,
	errors,
	sprintf(
		"Attribute '%v' value does not conform to the GenAI schema: %v",
		[sample.name, errors],
	),
) if {
	sample := _content_sample
	document := _content_document(sample.value)

	[matched, errors] := json.match_schema(document, sample.schema)
	not matched
}

# The document the schema describes: a structured value is that document
# already; a string is parsed first.
_content_document(value) := value if is_array(value)

_content_document(value) := value if is_object(value)

_content_document(value) := json.unmarshal(value) if {
	is_string(value)
	json.is_valid(value)
}

# An implementation that puts something other than JSON in a content attribute
# fails the same check, one step earlier: the schema cannot be applied to a
# value that never parsed.
deny contains _content_finding(
	sample.name,
	"value is not JSON",
	sprintf(
		"Attribute '%v' value is not JSON, so it cannot carry the GenAI content schema",
		[sample.name],
	),
) if {
	sample := _content_sample
	is_string(sample.value)
	not json.is_valid(sample.value)
}

# JSON-encoded strings are rejected in favor of structured AnyValue attributes;
# _content_document still parses them so inner checks run too.
deny contains _content_shape_finding(
	"genai_content_json_string",
	{"attribute": sample.name},
	concat("", [
		"Attribute '",
		sample.name,
		"' is a JSON-encoded string; emit a structured AnyValue instead.",
	]),
) if {
	sample := _content_sample
	is_string(sample.value)
	json.is_valid(sample.value)
}

# Producer-side check: message objects carrying unmapped top-level content
# fields (such as raw `{"role": ..., "content": ...}` or `tool_calls`) must
# populate a `parts` array instead. Redacted messages with only metadata
# (such as `{"role": "user"}`) are allowed because `parts` is optional.
deny contains _content_shape_finding(
	"genai_content_missing_parts",
	{"attribute": sample.name},
	concat("", [
		"Attribute '",
		sample.name,
		"' contains a message with unmapped content fields instead of a 'parts' array.",
	]),
) if {
	sample := _content_sample
	sample.name in _content_message_attributes
	document := _content_document(sample.value)
	is_array(document)
	some msg in document
	is_object(msg)
	keys := object.keys(msg)
	not "parts" in keys
	some key in _content_unmapped_message_keys
	key in keys
}

# Producer-side check: part types must be one of the schema's standard part
# types or prefixed with `gen_ai.provider.name` (e.g. `anthropic.search_result`).
deny contains _content_shape_finding(
	"genai_content_part_type",
	{"attribute": sample.name, "part_type": part_type},
	concat("", [
		"Attribute '",
		sample.name,
		"' contains unmapped part type '",
		part_type,
		"'; use a standard part type or prefix provider-specific types with gen_ai.provider.name.",
	]),
) if {
	sample := _content_sample
	def_name := _content_generic_part_defs[sample.name]
	known := sample.schema["$defs"][def_name].properties.type["not"].enum
	is_array(known)
	some part in _content_sample_parts
	part_type := part.type
	is_string(part_type)
	not part_type in known
	not _content_is_provider_prefixed(part_type)
}

# Producer-side check: catch raw provider `{"type": "text", "text": ...}` parts
# that forgot to rename `text` to `content`, while allowing redacted
# `{"type": "text"}` parts that omit `content` altogether.
deny contains _content_shape_finding(
	"genai_content_text_part",
	{"attribute": sample.name},
	concat("", [
		"Attribute '",
		sample.name,
		"' contains a 'text' part with a 'text' field instead of 'content'.",
	]),
) if {
	sample := _content_sample
	_content_generic_part_defs[sample.name]
	some part in _content_sample_parts
	part.type == "text"
	keys := object.keys(part)
	not "content" in keys
	"text" in keys
}

_content_sample_parts contains part if {
	sample := _content_sample
	sample.name in _content_message_attributes
	document := _content_document(sample.value)
	is_array(document)
	some msg in document
	is_object(msg)
	parts := msg.parts
	is_array(parts)
	some part in parts
	is_object(part)
}

_content_sample_parts contains part if {
	sample := _content_sample
	sample.name == "gen_ai.system_instructions"
	document := _content_document(sample.value)
	is_array(document)
	some part in document
	is_object(part)
}

_content_is_provider_prefixed(part_type) if {
	regex.match(`^[a-z0-9_]+(\.[a-z0-9_]+)+$`, part_type)
}

_content_shape_finding(id, context, message) := {
	"id":      id,
	"level":   "violation",
	"context": context,
	"message": message,
}

# PolicyFinding format per
# https://github.com/open-telemetry/weaver/blob/main/crates/weaver_live_check/README.md#policyfinding
_content_finding(attr_name, errors, message) := {
	"id":    "genai_content_schema",
	"level": "violation",
	"context": {
		"attribute": attr_name,
		"errors":    errors,
	},
	"message": message,
}
