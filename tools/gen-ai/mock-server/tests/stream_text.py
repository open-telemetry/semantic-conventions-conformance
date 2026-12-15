# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

from collections.abc import Sequence


def join_fragmented_text(pieces: Sequence[str]) -> str:
    """Reassemble nonempty text with one piece per decoded stream event."""
    assert sum(bool(piece.strip()) for piece in pieces) > 1, (
        "Expected non-whitespace text in multiple events"
    )
    return "".join(pieces)
