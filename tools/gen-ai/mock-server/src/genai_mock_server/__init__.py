"""Deterministic mock LLM server for GenAI conformance scenarios.

Provides OpenAI-compatible, Anthropic-compatible, Google GenAI, AWS Bedrock,
Cohere, Ollama, OpenAI Assistants, and hosted-agent (Anthropic Managed Agents,
Mistral Agents) endpoints that return deterministic responses. No real LLM
calls are made.

Provider endpoints are split across per-provider modules and registered as
Flask blueprints on a single app.

TODO: some providers keep module-level state (openai's stored/resumable
responses, the assistants threads), and one server is shared by every scenario
in a session, so state leaks across scenarios and races between Flask's
threads. Needs a reset the runner calls between scenarios, or per-session
state.
"""

import argparse

from flask import Flask

from . import (
    anthropic,
    anthropic_agents,
    assistants,
    bedrock,
    bedrock_agent,
    bedrock_agentcore,
    cohere,
    colbert,
    google_genai,
    mistral,
    mistral_agents,
    ollama,
    openai,
)

app = Flask(__name__)

for module in (
    openai,
    anthropic,
    anthropic_agents,
    google_genai,
    bedrock,
    bedrock_agent,
    bedrock_agentcore,
    cohere,
    assistants,
    mistral,
    mistral_agents,
    ollama,
    colbert,
):
    app.register_blueprint(module.bp)


@app.route("/health", methods=["GET"])
def health():
    return {"status": "ok"}


def main():
    parser = argparse.ArgumentParser(description="Mock LLM server")
    parser.add_argument("--port", type=int, default=8080, help="Port to listen on")
    parser.add_argument("--host", type=str, default="127.0.0.1", help="Host to bind to")
    args = parser.parse_args()
    app.run(host=args.host, port=args.port, debug=False)


if __name__ == "__main__":
    main()
