# frozen_string_literal: true

# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

require "excon"
require "opentelemetry/conformance/http"

module ExconScenario
  HTTPContract = OpenTelemetry::Conformance::HTTP

  module_function

  # Sends the selected contract request with a one-off Excon request.
  def run(base_url = HTTPContract.mock_server_url)
    HTTPContract.drive(base_url) do |method, url, body|
      response = Excon.new(url).request(
        method: method,
        headers: HTTPContract.client_headers(body),
        body: body
      )
      HTTPContract::Response.new(status: response.status, body: response.body)
    end
  end
end
