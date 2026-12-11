---
applyTo: "tools/gen-ai/mock-server/**"
---

# GenAI mock server

- Each distinct mock provider response and behavior is covered by a test in
  `tools/gen-ai/mock-server/tests` with inputs or state that make it observable
  and assertions on what clients rely on. Exercise alternate triggers
  independently, even when they return the same response.

- Success-path fixtures representing real client calls use inputs the provider
  API accepts, including required fields and collection sizes. This does not
  apply to tests of invalid input or intentional mock fallbacks.

- Mock provider responses are byte-identical for identical stateless requests. Stored OpenAI responses may depend on an earlier create, but replaying the same sequence from the same starting state produces the same bytes.
