# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: DSPy ColBERTv2 retrieval."""

import os

import dspy

colbert = dspy.ColBERTv2(url=os.environ["COLBERT_URL"])
colbert("What is OpenTelemetry?", k=2)
