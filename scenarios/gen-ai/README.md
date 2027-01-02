# GenAI scenarios

Scenario programs checked against the
[GenAI semantic conventions](https://github.com/open-telemetry/semantic-conventions-genai).

For installation and workload commands, see the
[Python](python/README.md#running) and [JavaScript](js/README.md#running)
language guides. What a `conformance.yaml` may declare is in the
[runner's README](../../tools/runner/README.md). What makes a run a *GenAI*
run (the registry pin, the advice policies, the reduction `data.json` is keyed
on) is in [`tools/gen-ai/runner`](../../tools/gen-ai/runner/README.md), and
the responses come from the
[mock LLM server](../../tools/gen-ai/mock-server/README.md). This file is only
about the scenarios themselves.

## The scenario tree

```
scenarios/gen-ai/<language>/<library>/
    scenarios/              the programs, one copy, shared
    <instrumentation>/      conformance.yaml, pyproject.toml, uv.lock, data.json
```

`<library>` is the library being exercised. `<instrumentation>` names the
instrumentation that produced the telemetry, so `opentelemetry-openai` is the
OpenTelemetry instrumentation for the openai client and
`opentelemetry-langchain-openai` is the OpenTelemetry langchain
instrumentation reaching OpenAI through `langchain-openai`. Both names are
labels for reading the tree. The runner never reads a path for meaning, so
what a run is about is whatever its `conformance.yaml` declares.

**Implementations that call the same client package share their programs**,
from `<library>/scenarios/`:

```yaml
run: uv run --frozen --project . opentelemetry-instrument python ../scenarios/inference.py
```

An implementation that reaches the provider through a different package
cannot run those files, so it keeps its own `scenarios/` beside its
`conformance.yaml`. `opentelemetry-langchain-openai` calls `ChatOpenAI`, not
`OpenAI`, so it has one; the programs still make the same exchange, which is
what keeps the two `data.json` files comparable.

```
openai/
    scenarios/                          the openai SDK programs
    opentelemetry-openai/               conformance.yaml, data.json
    opentelemetry-langchain-openai/
        scenarios/                      the ChatOpenAI programs
        conformance.yaml, data.json
```

`--project .` runs a program in the implementation directory's own
environment, which uv syncs from the `pyproject.toml` there. Each
implementation gets its own, so zero-code never finds a neighbour's
instrumentation installed. That is the constraint on adding an implementation:
its environment must hold only its own instrumentation, or someone else's
spans land in the results. So a scenario program never names an
instrumentation, and never imports OpenTelemetry.

Client libraries can also emit OpenTelemetry themselves. Disable that telemetry
in environments measuring a separate instrumentation, as the Anthropic
implementations do with `ANTHROPIC_OPEN_TELEMETRY: "false"`. Keep it enabled in
the `native` environment.

## The scenario contract

Each class below defines one exchange. Every library makes that same exchange,
in its own SDK's names, so their `data.json` files compare directly.

Every request carries one system instruction and one user turn.

`inference` and `streaming` additionally carry every sampling option the
conventions have an attribute for and the API accepts: `max_tokens`,
`temperature`, `top_p`, `top_k`, `stop_sequences`, `seed`,
`frequency_penalty` and `presence_penalty`. Anthropic has no seed and OpenAI
no top-k, so those requests omit them. The other classes carry `max_tokens`
and `temperature` only, because what they are there to exercise is the
exchange, and the sampling attributes are already covered.

| Class | Applies to | The exchange | What it is for |
| --- | --- | --- | --- |
| `inference` | llm client | one non-streaming call | request, response and usage attributes, and both metrics |
| `streaming` | llm client | the same call, streamed, consumed to the end | what an instrumentation can only report once the last chunk lands |
| `structured_output` | llm client | one call naming a JSON schema | `gen_ai.output.type` |
| `multimodal` | llm client; agentic | one call per non-text content kind the client, provider endpoint, and model support together | the *shape* of recorded content, per-modality token counts |
| `embeddings` | llm client | one batched call with an explicit encoding format and dimension count | the embeddings span type |
| `tool_calling` | llm client | two round trips: tool definitions and the requested call, then the tool result travelling back as input | tool definitions and calls on both sides of the exchange |
| `server_tool_calling` | llm client | one call enabling the provider's hosted web search; the provider runs it and returns the call and, where the API exposes one, its result | server tool call and result message parts, with no `execute_tool` span |
| `automatic_tool_calling` | llm client; agentic | the same exchange, with the SDK or framework running the tool and sending the result back | tool execution as a span, not a message |
| `inference_beta` | llm client | same as `inference`, through the SDK's beta API | coverage of beta inference endpoints |
| `streaming_beta` | llm client | same as `streaming`, through the SDK's beta API | coverage of beta streaming endpoints |
| `tool_calling_beta` | llm client | same as `tool_calling`, through the SDK's beta API | coverage of beta tool calling |
| `server_tool_calling_beta` | llm client | same as `server_tool_calling`, through the SDK's beta API | coverage of beta hosted tools |
| `inference_raw_response` | llm client | same as `inference`, through `with_raw_response` and `parse()` | deferred response parsing path |
| `streaming_raw_response` | llm client | same as `streaming`, through `with_raw_response` and `parse()` | deferred streaming response parsing path |
| `inference_beta_raw_response` | llm client | same as `inference_beta`, through `with_raw_response` and `parse()` | beta deferred response parsing path |
| `streaming_beta_raw_response` | llm client | same as `streaming_beta`, through `with_raw_response` and `parse()` | beta deferred streaming response parsing path |
| `automatic_tool_calling_streaming` | llm client | streamed automatic tool calling | streaming timing metrics alongside automatic tool execution |
| `interactions_inference` | llm client | one Interactions API inference call with sampling options and output format | Interactions API `chat` span and request/response attributes |
| `interactions_tool_calling` | llm client | two Interactions API round trips with function declarations and `FunctionResultStep` | tool definitions and calls on the Interactions API |
| `interactions_server_tool_calling` | llm client | one Interactions API call enabling hosted Google Search | server tool call and result steps on the Interactions API |
| `interactions_multimodal` | llm client | one Interactions API call carrying inline and URI image, audio, video, and document inputs | non-text content part shapes on the Interactions API |
| `interactions_fetch` | llm client | one non-streaming `interactions.get()` call by id | `fetch_response` span and operation duration without inference |
| `interactions_fetch_streaming` | llm client | one streaming `interactions.get(..., stream=True)` call | streaming `fetch_response` coverage without inference |
| `interactions_agent_streaming` | llm client | one streamed background managed-agent interaction (`interactions.create(agent=..., stream=True)`) | remote `invoke_agent` span and duration metric |
| `interactions_continuation` | llm client | one Interactions API call that spans two automatic continuation hops | single inference span across SDK continuation hops |
| `interactions_continuation_streaming` | llm client | the same two-hop continuation exchange, streamed to completion | streaming timing metrics across SDK continuation hops |
| `invoke_agent` | agentic; bedrock | one agent run, no tools | the agent span on its own |
| `nested_agent` | agentic | coordinator resumes after calling a researcher as a tool, which calls a search agent as a tool; use two model IDs | agent invocation hierarchy and usage attribution across models |
| `nested_agent_opaque_delegate` | agentic | same coordinator and researcher, but the search delegate runs in a separate process and returns only result text, without usage | an opaque descendant boundary; not a distributed trace propagation test |
| `text_completion` | llm client | one non-streaming legacy text completion call | `text_completion` operation on legacy completion endpoints |
| `text_completion_streaming` | llm client | the same legacy completion, streamed, consumed to the end | streaming timing metrics and final usage on legacy completions |
| `responses_streaming` | llm client; openai-compatible | one streamed Responses API call via `responses.create(..., stream=True)`, consumed to the end | streaming Responses API coverage |
| `responses_tool_calling` | llm client | two Responses API round trips with function tool definitions and `function_call_output` | tool definitions and calls on the Responses API |
| `responses_conversation` | llm client | Responses API turns using `previous_response_id` and `conversation` | `gen_ai.request.previous_response.id` and `gen_ai.conversation.id` |
| `responses_compaction` | llm client | one Responses API call requesting server-side context compaction | `gen_ai.conversation.compacted` |
| `responses_fetch` | llm client | one non-streaming `responses.retrieve()` call by id | `fetch_response` span and operation duration without inference |
| `responses_fetch_streaming` | llm client | one streaming `responses.retrieve(..., stream=True, starting_after=...)` call | streaming `fetch_response` coverage without inference |
| `responses_multimodal` | llm client | one Responses API call carrying an `input_image` content block | non-text content part shape on the Responses API |
| `responses_structured_output` | llm client | one `responses.parse()` call naming a structured output schema | `gen_ai.output.type` on the Responses parse path |
| `execute_tool` | agentic | one tool invoked directly outside any agent | standalone tool execution span |
| `runtime_error` | agentic | one agent runtime turn that raises an error | `error.type` and error status on an agent span |
| `agent_streaming` | agentic | one streamed agent run with a tool, consumed to the end | streaming agent and tool execution telemetry |
| `workflow` | agentic | one chain, no agent | the workflow span on its own |
| `workflow_streaming` | agentic | one streamed workflow run, consumed to the end | streaming workflow execution telemetry |
| `workflow_background` | agentic | one background workflow run awaited to completion | background workflow execution telemetry |
| `responses` | openai-compatible | one OpenAI Responses API model call with tool execution | Responses API model and tool telemetry |
| `retrieval` | agentic; bedrock | one retriever query over a small fixed document set or knowledge base, `top_k` set explicitly, no chat call | the retrieval span on its own: query, documents, `top_k`, data source |
| `invoke_model` | bedrock | one Bedrock `invoke_model` chat call | InvokeModel chat request, response and usage attributes |
| `invoke_model_streaming` | bedrock | one streamed Bedrock `invoke_model_with_response_stream` call, consumed to the end | streaming InvokeModel response and usage attributes |
| `invoke_inline_agent` | bedrock | one Bedrock Agent Runtime `invoke_inline_agent` call | inline agent invocation span and attributes |
| `retrieve_and_generate` | bedrock | one Bedrock Agent Runtime `retrieve_and_generate` call | knowledge-base retrieve-and-generate exchange |
| `retrieve_and_generate_streaming` | bedrock | one streamed Bedrock Agent Runtime `retrieve_and_generate_stream` call, consumed to the end | streamed retrieve-and-generate exchange |
| `send_message` | agent protocol | one blocking message send, which the agent answers by completing a task | client and server spans, with the task, message and agent attributes |
| `send_streaming_message` | agent protocol | the same send, streamed, consumed to the end | what an instrumentation can only report from the stream's events |
| `get_task` | agent protocol | one read of a task the agent already holds | the task attributes without a message exchange |
| `task_not_found` | agent protocol | one read of a task ID the agent does not hold, failing | `error.type` on both sides |

*llm client* means an LLM client SDK such as `openai` or `anthropic`.
*agentic* means a framework that drives a run, such as `langchain` or
`openai-agents`. *agent protocol* means an SDK for an agent-to-agent
protocol, such as `a2a-sdk`. Keep the groups in separate directories: a
directory covers one group, except when an agentic framework exposes its own
model or embedder adapters and runs the matching client classes too.
`automatic_tool_calling` is the one class the llm client and agentic groups
share, so it is the one that compares across them.

An agent protocol program serves a stub agent and calls it in the same
process, so one run records both the client and the server side. No model
is involved, so it needs no mock server, and its message is one user turn
with no system instruction or sampling options. Every request is scoped to a
tenant and the message references an earlier task, because the conventions
have an attribute for each.

A library gets a scenario for every class its API supports. Anthropic has no
embeddings API, so `anthropic/` has no embeddings scenario. The OpenAI Python
SDK does not run tools, so `openai/` has no automatic tool calling scenario. A
class the API supports but the instrumentation does not still gets a scenario,
and the gap lands in `data.json`.

## What is covered

Each row is one library and the classes it covers. Implementations that call
the same client package run the same programs; one that reaches the library
through a different package runs its own, making the same exchanges. Either
way the `data.json` files compare. Where an implementation covers fewer
classes than the row, the row says so.

| Library | Classes | Implementations |
| --- | --- | --- |
| `a2a-sdk` | send_message, send_streaming_message, get_task, task_not_found, over JSON-RPC | `native` (`a2a.plugins.otel`, the SDK's OpenTelemetry plugin) |
| `ag2` | invoke_agent, automatic_tool_calling | `native` (the library's `TelemetryMiddleware`)<br>no `openinference`: its AG2 instrumentation supports only AG2 below 1.0<br>no `openllmetry` for this library |
| `agent-framework` | invoke_agent, automatic_tool_calling | `native`<br>no `openinference`: the package is a span processor over the library's own spans, not an instrumentation of it, so it adds no coverage<br>no `openllmetry` for this library |
| `agno` | workflow, workflow_streaming, workflow_background, invoke_agent, agent_streaming, automatic_tool_calling, inference, streaming, responses, responses_streaming, multimodal, embeddings, retrieval | `opentelemetry-agno`, `openinference`, `openllmetry` |
| `anthropic` | inference, streaming, tool_calling, server_tool_calling, automatic_tool_calling, multimodal, inference_beta, streaming_beta, tool_calling_beta, server_tool_calling_beta, inference_raw_response, streaming_raw_response, inference_beta_raw_response, streaming_beta_raw_response | `opentelemetry-anthropic`, `opentelemetry-langchain-anthropic`, `openinference`, `openllmetry`, `native`<br>no automatic_tool_calling, beta, or raw_response in `opentelemetry-langchain-anthropic`: langchain binds tools without running them outside an agent and does not expose Anthropic's beta or raw-response SDK wrappers |
| `autogen` | invoke_agent, automatic_tool_calling | `native`, `openinference`<br>no `openllmetry` for this library |
| `bedrock` | Converse (inference, streaming, tool_calling), InvokeModel (embeddings, invoke_model, invoke_model_streaming), Agent Runtime (invoke_agent, invoke_inline_agent, retrieval, retrieve_and_generate, retrieve_and_generate_streaming) | `opentelemetry-botocore`, `opentelemetry-bedrock`, `openinference`, `openllmetry` |
| `cohere` | inference, streaming, tool_calling, structured_output, multimodal, embeddings | `openinference`<br>no `openllmetry`: does not support cohere v7 |
| `crewai` | workflow, invoke_agent, automatic_tool_calling, multimodal, execute_tool, plus `agent_kickoff` (standalone `Agent.kickoff` with a tool outside a Crew) | `openinference`, `openllmetry`<br>no `opentelemetry-crewai` yet: `opentelemetry-instrumentation-genai-crewai` is not published to PyPI yet |
| `dspy` | invoke_agent, automatic_tool_calling, inference, streaming, tool_calling, structured_output, multimodal, embeddings, retrieval, execute_tool | `opentelemetry-dspy`, `openinference`<br>no `openllmetry` for this library |
| `google-adk` | invoke_agent, automatic_tool_calling | `native`, `openinference`<br>no `openllmetry` for this library |
| `google-genai` | inference, streaming, tool_calling, server_tool_calling, automatic_tool_calling, automatic_tool_calling_streaming, structured_output, multimodal, embeddings, interactions_inference, interactions_tool_calling, interactions_server_tool_calling, interactions_multimodal, interactions_fetch, interactions_fetch_streaming, interactions_agent_streaming, interactions_continuation, interactions_continuation_streaming | `opentelemetry-google-genai`, `openinference`, `openllmetry` |
| `groq` | inference, streaming, tool_calling, structured_output, multimodal, embeddings | `openinference`, `openllmetry` |
| `haystack` | workflow, invoke_agent, automatic_tool_calling | `native`, `openinference`<br>no `openllmetry`: does not support Haystack 3 |
| `langchain` | workflow, invoke_agent, automatic_tool_calling, retrieval | `opentelemetry-langchain`, `openinference`, `openllmetry` |
| `litellm` | inference, streaming, tool_calling, structured_output, multimodal, embeddings | `native`, `openinference`, `openllmetry` |
| `llama-index` | workflow, invoke_agent, automatic_tool_calling, retrieval | `opentelemetry-llama-index`, `native`, `openinference`<br>no `openllmetry`:  does not record anything for modern versions |
| `mistral` | inference, streaming, tool_calling, structured_output, multimodal, embeddings | `native`, `openinference`<br>no `openllmetry`: does not support mistralai 3's client namespace |
| `ollama` | inference, streaming, tool_calling, structured_output, multimodal, embeddings | `opentelemetry-ollama`, `openinference`, `openllmetry` |
| `openai` | inference, streaming, tool_calling, server_tool_calling, structured_output, multimodal, embeddings, text_completion, text_completion_streaming, responses_streaming, responses_tool_calling, responses_conversation, responses_compaction, responses_fetch, responses_fetch_streaming, responses_multimodal, responses_structured_output. server_tool_calling uses the Responses API, the only one with hosted tools | `opentelemetry-openai`, `opentelemetry-langchain-openai`, `openinference`, `openllmetry`<br>`opentelemetry-langchain-openai` covers inference, streaming, tool_calling, server_tool_calling, structured_output, multimodal, embeddings, text_completion, text_completion_streaming, and responses_multimodal |
| `openai-agents` | invoke_agent, automatic_tool_calling, nested_agent, nested_agent_opaque_delegate. The Agents SDK wraps every run in a trace, so the workflow span comes with each of those rather than from a scenario of its own | `opentelemetry-openai-agents`, `openinference`, `openllmetry` |
| `portkey` | inference, streaming, tool_calling, server_tool_calling, structured_output, multimodal, embeddings | `opentelemetry-portkey`, `openinference`<br>no `openllmetry` for this library |
| `pydantic-ai` | invoke_agent, automatic_tool_calling | `native`<br>no `openinference`: the package is a span processor over the library's own spans, not an instrumentation of it, so it adds no coverage<br>no `openllmetry` for this library |
| `qwen-agent` | invoke_agent, automatic_tool_calling. Assistant runs its Memory sub-agent, so each run carries a second agent span | `opentelemetry-qwen-agent`<br>no `openinference` or `openllmetry` for this library |
| `qwenpaw` | invoke_agent, multimodal, plus `runtime_error` (failing command turn for `error.type`). QwenPaw delegates model and tool calls to AgentScope, so it emits only `invoke_agent` spans | `opentelemetry-qwenpaw`<br>no `openinference` or `openllmetry` for this library |
| `semantic-kernel` | invoke_agent, automatic_tool_calling | `native` (behind the library's experimental `SEMANTICKERNEL_EXPERIMENTAL_GENAI_*` switches)<br>no `openinference` or `openllmetry` for this library |
| `smolagents` | invoke_agent, automatic_tool_calling, inference, streaming, tool_calling, structured_output, multimodal | `opentelemetry-smolagents`, `openinference`<br>no `openllmetry` for this library |
| `strands-agents` | invoke_agent, automatic_tool_calling | `native`<br>no `openinference`: the package is a span processor over the library's own spans, not an instrumentation of it, so it adds no coverage<br>no `openllmetry` for this library |
| `together` | inference, streaming, tool_calling, structured_output, multimodal, embeddings | `openinference`<br>no `openllmetry`: not compatible with together 2 |

The conventions also cover memory and planning. No instrumentation here emits
them, so there is no class for them yet.

Each class is one file, and each file gets its own weaver report.

The table above covers Python. JavaScript uses the same exchanges and class
files, with these implementations:

| Library | Classes | Implementations |
| --- | --- | --- |
| `beeai-framework` | invoke_agent, automatic_tool_calling, execute_tool, workflow, inference, streaming, tool_calling, structured_output, multimodal, embeddings | `opentelemetry-beeai`<br>no server_tool_calling: `beeai-framework`'s OpenAI adapter uses the Chat Completions API, which does not expose hosted web search |
| `openai` | inference, streaming, tool_calling, server_tool_calling, automatic_tool_calling, structured_output, multimodal, embeddings | `opentelemetry-openai` |
| `tanstack-ai` | inference, streaming, tool_calling, automatic_tool_calling, structured_output, multimodal, embeddings | `native` (`@tanstack/ai/middlewares/otel`)<br>no server_tool_calling: `@tanstack/ai-openai` always sets `stream: true`, which `genai-mock-server` rejects with 400 for `web_search`<br>note on inference: `@tanstack/ai` 1.13.1 delegates `runNonStreamingText` to `runStreamingText` with `stream: true`, so `inference` sends the same streaming request as `streaming` |
| `vercel-ai` | inference, streaming, tool_calling, server_tool_calling, automatic_tool_calling, structured_output, multimodal, embeddings | `native` (`@ai-sdk/otel`, the AI SDK's first-party telemetry integration) |

## Third-party and native instrumentations

An implementation directory is named after whatever produced the telemetry:

- `opentelemetry-…` for an OpenTelemetry instrumentation, after its package
  with the `instrumentation` and `genai` parts dropped, plus the provider when
  it is reached through another package: `opentelemetry-langchain-openai`.
- `openinference` or `openllmetry` for a third-party suite, after the project
  rather than its package.
- `native` for the library and its first-party plugins.

Telemetry that needs programmatic configuration rather than an environment
variable gets an entry program beside `conformance.yaml`, one per scenario,
which makes that call, imports the shared program and waits for whatever the
library flushes in the background. The scenarios stay shared, so the
directory compares with the ones beside it.

## Content capture

Each directory measures with content capture enabled, by default or through
an opt-in. This lets one run measure content on spans and, where emitted, in
the `gen_ai.client.inference.operation.details` event. OpenTelemetry Python
instrumentations read `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT` and
OpenTelemetry JavaScript instrumentations read
`OTEL_INSTRUMENTATION_GENAI_CAPTURE_CONTENT`; third-party and native ones use
their own settings when needed.

`a2a-sdk/native` is the exception: the A2A plugin records no message
content, so there is nothing to turn on.

Set it per directory, never per scenario. `data.json` is a union across the
directory's scenarios, so a directory mixing capture modes records the union
of both.

## Measuring, not testing

Scenarios here declare no expectations: no span counts, no required metrics,
no `expected_violations`. Those are tests, and a test belongs with the
instrumentation it covers, which is `opentelemetry-python-genai` for these
implementations. What this repo owns is the measurement.

Runs are `--report-only`, so a semconv finding is recorded, not a build
break. A scenario that crashed still fails, because then there is no
measurement to report.
