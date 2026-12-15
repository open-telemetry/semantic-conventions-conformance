---
applyTo: "tools/gen-ai/mock-server/**"
---

# GenAI mock server

- Mock provider responses are byte-identical for identical stateless requests. Stored OpenAI responses may depend on an earlier create, but replaying the same sequence from the same starting state produces the same bytes.

- Cover each distinct mock provider response and behavior in `tools/gen-ai/mock-server/tests`. Use inputs and assertions that catch a broken behavior, including when the mock ignores a request option or value that should change the response. Check what clients or scenarios rely on, including stream framing, without pinning incidental details such as exact delta counts. Use inputs or state that make the test fail if the behavior is missing or its trigger is ignored. For example, test valid requests with and without the trigger.

- Variants of the same behavior share a test, with separate cases or parameters as needed.

- Keep provider-specific protocol assertions in single-provider test functions.

- Exercise alternate triggers independently, even when they return the same response. Cover combinations only when the triggers interact in a client-visible way.

- Test only requests that a client library for the provider can send, including malformed requests the client lets through. Do not test requests no client sends, such as wire fields the provider's API does not define. For hand-built fixtures, check the whole request against the SDK's normal validation and serialization.

- Success-path fixtures representing real client calls use inputs the provider API accepts, including required fields and collection sizes. This covers the whole request behind each new or changed success assertion, including unchanged setup lines and shared helpers. Tests of invalid input and intentional mock fallbacks are exempt.

- Expect the outcome the provider returns for the request. Successful responses must match the provider's format, including structured output, and requests the provider rejects must get an error rather than an invented success. Match the provider's conditions for returning a field or value, even when the value is canned.

- Don't add request validation only to reject requests the mock used to accept. Remove the fallback instead.
