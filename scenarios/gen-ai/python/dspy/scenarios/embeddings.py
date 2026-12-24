# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: DSPy Embedder embeddings."""

import dspy

embedder = dspy.Embedder(
    "openai/text-embedding-3-small",
    caching=False,
    encoding_format="float",
    dimensions=256,
)
embedder(["Say this is a test", "And this is another one"])
