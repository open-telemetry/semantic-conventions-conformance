# GenAI mock LLM server

A Flask server that returns fixed responses in each provider's API format.
Conformance scenarios use real client libraries against it, without provider
credentials or recorded cassettes.

```sh
genai-mock-server --port 8080          # or: python -m genai_mock_server
curl localhost:8080/health
```

Declare the server under `server:` in `conformance.yaml`. The runner starts it
and supplies its URL as `${MOCK_SERVER_URL}`.

## Supported APIs

| Blueprint | Endpoints |
| --- | --- |
| `anthropic` | `/v1/messages`, including client tools, non-streaming web search, streaming text and compaction |
| `anthropic_agents`, `mistral_agents` | hosted-agent creation |
| `assistants` | OpenAI Assistants, threads and runs, including streamed runs and tool output submission |
| `bedrock` | `converse`, `converse-stream`, `invoke`, `invoke-with-response-stream` |
| `bedrock_agent`, `bedrock_agentcore` | agent and inline agent invocation, knowledge-base retrieval/generation (including streaming), the memory APIs, and evaluator lookup and evaluation |
| `cohere` | `/v1` and `/v2` chat and embed |
| `colbert` | `/colbert/api/search` (`GET` and `POST` ColBERTv2 passage search) |
| `google_genai` | Gemini and Vertex content generation, code execution, and interaction creation/retrieval with Google Search; Gemini under both `/v1/…` (google-genai 3) and `/v1beta/…` (google-genai 2), except agent creation, which is `/v1beta/agents` only because `/v1/agents` is Anthropic's |
| `mistral` | chat completions, FIM and embeddings, under `/mistral/v1/…` |
| `ollama` | `/api/chat`, including tool use and NDJSON streaming, and `/api/embed` |
| `openai` | chat completions, legacy completions, embeddings and the Responses API (including non-streaming web search and structured JSON schema output), under `/v1/…`, the Azure `/openai/deployments/<deployment>/…` paths, and bare paths |

Responses depend on the request's model, tools, and streaming options. Most
endpoints return fixed IDs and token counts; resource-creation endpoints may
assign new IDs. Streaming formats follow the provider's API. For Bedrock Agent
`InvokeAgent`, set `streamingConfigurations.streamFinalResponse` to `true` to
receive the final text across multiple events, and set `enableTrace` to `true`
to get the orchestration trace events that carry the token usage. A stored OpenAI Responses
`background` request answered with a message, without streaming, comes back
`queued`. Its first `GET` reports `in_progress` with no output or usage, and
later `GET`s return the completed response. Storage is on by default.

## Google interactions and hosted tools

`GET /v1/interactions/{id}` (or `/v1beta/…`) returns a completed interaction with the requested
ID, model output, and token usage, or an SSE stream when called with `stream=true`. No create
request is needed, so a fetch scenario emits only retrieval telemetry. `POST /v1/interactions`
(or `/v1beta/…`) also supports managed agents (`agent`), function tool calls, streaming SSE,
and two-hop continuation triggered by `[MOCK_REQUIRES_CONTINUATION]` in the input.

Non-streaming Gemini and Vertex `generateContent` requests with `codeExecution`
return fixed code and execution results. With `googleSearch` they return
grounding metadata and a text answer, plus `toolCall`/`toolResponse` parts when
`toolConfig.includeServerSideToolInvocations` is set. Sent next to
`functionDeclarations`, the answer is a function call instead of text.
Interaction creation requests with `google_search` return a search call, its
result, and model output. The server does not execute code or search the web.

## OpenAI

For OpenAI chat completions, streamed or not, markers in the last user message select alternate outcomes:
- `[MOCK_EMPTY_COMPLETION]` returns an empty completion with `completion_tokens: 0`.
- `[MOCK_BAD_REQUEST]` returns a 400 `invalid_request_error` with no usage.
- `[MOCK_INCOMPLETE]` returns `finish_reason: "length"` with partial output.
- `[MOCK_CONTENT_FILTER]` returns `finish_reason: "content_filter"`.
- `[MOCK_USAGE_DETAILS]` adds cached, cache-write, and reasoning token breakdowns to `usage`.
- `[MOCK_REASONING_CONTENT]` adds `reasoning_content` to assistant messages or stream deltas.

Chat completions also return OpenRouter-style generated `images` when `modalities` includes `"image"`, and stream `delta.audio` chunks when `stream: true` and `modalities` includes `"audio"`. `POST /v1/files` (and `/openai/v1/files`, `/files`) accepts file uploads and returns a fixed `file-mock-001` metadata object.

Markers in earlier turns or in system, assistant, or tool messages are ignored.

`POST /v1/responses` (and `/openai/v1/responses`) also honors `[MOCK_BAD_REQUEST]` (400 `invalid_request_error`)
and `[MOCK_INCOMPLETE]` (`status: "incomplete"` with `incomplete_details.reason: "max_output_tokens"` and partial output)
in the last user input, as well as `tool_choice` naming a specific function tool. Responses and their tool definitions are stored by default.
Set `store: false` to skip storage unless the request creates a background
stream. The mock keeps background stream responses in memory until it exits so
clients can resume them with `stream=true&starting_after=<seq>`, even when the
response requests a function call.
`GET /v1/responses/{id}` returns the stored response if one exists. Prefixed IDs
`resp-failed*`, `resp-incomplete*`, and `resp-cancelled*` return canned responses
with those statuses, and `resp-stream*` returns a canned resumable stream when
called with `stream=true`. Otherwise, if no stored response matches the ID, it returns
a canned completed response with `tools: []`.

## Adding a response

Add missing fields or endpoints to the provider module and cover them in
`tests/`. Keep responses deterministic so scenarios can assert their values.

This server was moved from
`semantic-conventions-genai/reference/src/semconv_genai/mock_server`. That copy
remains during migration; add changes here.
