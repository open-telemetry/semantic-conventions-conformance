---
applyTo: "tools/gen-ai/mock-server/**"
---

# GenAI mock server

- Mock provider responses are byte-identical for identical stateless requests. Stored OpenAI responses may depend on an earlier create, but replaying the same sequence from the same starting state produces the same bytes.

- Cover each distinct mock provider response and behavior in `tools/gen-ai/mock-server/tests`. Assert on what clients rely on, including stream framing, using inputs or state that make the test fail if the behavior is missing or its trigger is ignored.

- Exercise alternate triggers independently, even when they return the same response. Cover combinations only when the triggers interact in a client-visible way.

- Test only wire requests a provider client can send, including malformed requests it lets through. For real client success paths, use only triggers the endpoint and API version honor.

- Success-path fixtures representing real client calls use inputs the provider API accepts, including required fields and collection sizes. This does not apply to tests of invalid input or intentional mock fallbacks.

- Expect the outcome the provider returns for the request. Successful responses must match the provider's format, including structured output, and requests the provider rejects must get an error rather than an invented success.

- Don't add request validation only to reject requests the mock used to accept. Remove the fallback instead.
