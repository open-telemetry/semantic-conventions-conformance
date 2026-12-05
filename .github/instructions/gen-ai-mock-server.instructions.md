---
applyTo: "tools/gen-ai/mock-server/**"
---

# GenAI mock server

- Cover each distinct mock provider response and behavior in
  `tools/gen-ai/mock-server/tests`. Assert on what clients rely on, using inputs
  or state that make the test fail if the behavior is missing or its trigger
  is ignored.

- Exercise alternate triggers independently, even when they return the same
  response. Cover combinations only when the triggers interact in a
  client-visible way.

- For successful exchanges, use provider-supported inputs and expect responses
  that match the provider's format, including structured output. Test
  unsupported inputs only when a conformance scenario needs the error response
  or the test protects a documented mock limit.

- Mock provider responses are byte-identical for identical stateless requests. Stored OpenAI responses may depend on an earlier create, but replaying the same sequence from the same starting state produces the same bytes.
