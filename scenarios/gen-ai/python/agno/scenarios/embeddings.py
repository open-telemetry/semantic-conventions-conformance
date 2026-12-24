# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: Agno OpenAIEmbedder embeddings."""

from agno.knowledge.embedder.openai import OpenAIEmbedder

embedder = OpenAIEmbedder(
    id="text-embedding-3-small",
    dimensions=256,
    encoding_format="float",
)
embedder.get_embedding_and_usage("The quick brown fox jumps over the lazy dog")
