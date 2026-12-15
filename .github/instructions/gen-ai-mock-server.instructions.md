---
applyTo: "tools/gen-ai/mock-server/**"
---

# GenAI mock server

- Mock provider responses are byte-identical for identical stateless requests. Stored OpenAI responses may depend on an earlier create, but replaying the same sequence from the same starting state produces the same bytes.

- Cover each distinct mock provider response and behavior in `tools/gen-ai/mock-server/tests`. Use inputs and assertions that catch a broken behavior, including when the mock ignores a request option or value that should change the response. Check what clients or scenarios rely on, not incidental details such as exact delta counts.

- Variants of the same behavior share a test, with separate cases or parameters as needed. Keep a distinct follow-up behavior in its own test if only some variants exercise it.

- Provider tests reuse common assertions for shared behavior.

- Protocol-specific assertions stay in the relevant provider's tests.

- Exercise alternate triggers independently, even when they return the same response. Cover combinations only when the triggers interact in a client-visible way.

- Test only requests that a client library for the provider can send, including malformed requests the client lets through. Do not test requests no client sends, such as wire fields the provider's API does not define. For hand-built fixtures, check the whole request against the SDK's normal validation and serialization.

- Success-path fixtures representing real client calls use inputs the provider API accepts, including required fields and collection sizes. This does not apply to tests of invalid input or intentional mock fallbacks.

- Expect the outcome the provider returns for the request. Successful responses must match the provider's format, including structured output, and requests the provider rejects must get an error rather than an invented success.

- Don't add request validation only to reject requests the mock used to accept. Remove the fallback instead.
