# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

import json
import struct
import zlib


def aws_events(response):
    assert response.mimetype == "application/vnd.amazon.eventstream"
    data = response.data
    events = []
    offset = 0
    while offset < len(data):
        total, header_length, prelude_crc = struct.unpack_from("!III", data, offset)
        assert total >= 16 + header_length
        assert offset + total <= len(data)
        frame = data[offset : offset + total]
        assert zlib.crc32(frame[:8]) == prelude_crc
        assert zlib.crc32(frame[:-4]) == struct.unpack("!I", frame[-4:])[0]
        headers = {}
        position = 12
        while position < 12 + header_length:
            name_length = frame[position]
            position += 1
            name = frame[position : position + name_length].decode()
            position += name_length
            assert frame[position] == 7
            value_length = struct.unpack_from("!H", frame, position + 1)[0]
            position += 3
            headers[name] = frame[position : position + value_length].decode()
            position += value_length
        assert position == 12 + header_length
        assert headers[":message-type"] == "event"
        assert headers[":content-type"] == "application/json"
        events.append((headers[":event-type"], json.loads(frame[position:-4])))
        offset += total
    assert offset == len(data)
    return events
