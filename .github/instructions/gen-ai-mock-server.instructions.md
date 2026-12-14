---
applyTo: "tools/gen-ai/mock-server/**"
---

# GenAI mock server

- Mock provider responses are byte-identical for identical stateless requests. Stored OpenAI responses may depend on an earlier create, but replaying the same sequence from the same starting state produces the same bytes.

- Cover each distinct mock provider response and behavior in `tools/gen-ai/mock-server/tests`. Assert on what clients rely on, including stream framing and, when the request enables incremental content delivery and nonempty content is expected, fragmentation (for text, reconstruct the expected message from decoded events and require non-whitespace text in multiple events). Don't pin incidental details such as exact delta counts. Use inputs or state that make the test fail if the behavior is missing, its trigger is ignored, or an option's value is ignored when the outcome depends on it.

- Exercise alternate triggers independently, even when they return the same response. Cover combinations only when the triggers interact in a client-visible way.

- Test only requests that a client library for the provider can send, including malformed requests the client lets through. Do not test requests no client sends, such as wire fields the provider's API does not define. For hand-built fixtures, check the whole request against the SDK's normal validation and serialization.

- Success-path fixtures representing real client calls use inputs the provider API accepts, including required fields and collection sizes. This does not apply to tests of invalid input or intentional mock fallbacks.

- Expect the outcome the provider returns for the request. Successful responses must match the provider's format, including structured output, and requests the provider rejects must get an error rather than an invented success.

- Don't add request validation only to reject requests the mock used to accept. Remove the fallback instead.
