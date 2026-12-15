# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0


def streamed_tool_calls(batches, *, require_argument_continuation=False):
    """Reassemble indexed tool calls from the batches in successive events."""
    calls = {}
    continued = set()
    for batch in batches:
        earlier_calls = set(calls)
        for call in batch:
            index = call["index"]
            function = call.get("function", {})
            if index not in calls:
                calls[index] = {
                    "id": call["id"],
                    "type": call["type"],
                    "function": {"name": "", "arguments": ""},
                }
            elif index in earlier_calls and function.get("arguments", "").strip():
                continued.add(index)
            accumulated = calls[index]
            for field in ("id", "type"):
                if field in call:
                    assert accumulated[field] == call[field]
            for field in ("name", "arguments"):
                accumulated["function"][field] += function.get(field, "")
    if require_argument_continuation:
        assert calls and calls.keys() <= continued, (
            "Expected arguments in a later tool-call event"
        )
    return calls
