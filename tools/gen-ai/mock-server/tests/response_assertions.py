# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0


def post_deterministically(client, path, body, *, headers=None):
    response = client.post(path, json=body, headers=headers)
    assert response.status_code == 200
    replay = client.post(path, json=body, headers=headers)
    assert replay.status_code == 200
    assert replay.data == response.data
    return response
