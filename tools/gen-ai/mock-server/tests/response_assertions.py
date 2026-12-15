# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0


def post_deterministically(client, path, body, *, headers=None):
    response = client.post(path, json=body, headers=headers)
    assert response.status_code == 200
    assert client.post(path, json=body, headers=headers).data == response.data
    return response


def assert_seattle_weather_call(name, arguments):
    assert name == "get_current_weather"
    assert arguments == {"location": "Seattle"}


def assert_portland_forecast(result):
    assert result == {"location": "Portland", "temperature": 17}
