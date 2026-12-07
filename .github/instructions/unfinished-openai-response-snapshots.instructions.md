---
applyTo: "tools/gen-ai/mock-server/src/genai_mock_server/**"
---

# Unfinished OpenAI response snapshots

- The mock OpenAI Responses API uses one shared construction for unfinished snapshots in SSE lifecycle events and non-streaming replies. The snapshot sets the appropriate `status`, returns `output: []` and `usage: null`, and leaves the completed response unchanged.
