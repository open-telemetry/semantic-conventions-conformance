# frozen_string_literal: true

# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

require "minitest/autorun"
require_relative "../../../scenarios/client"

class ExconScenarioClientTest < Minitest::Test
  HTTPContract = OpenTelemetry::Conformance::HTTP

  def setup
    @index = ENV[HTTPContract::SCENARIO_INDEX_VARIABLE]
    @mock = Excon.defaults[:mock]
    Excon.defaults[:mock] = true
    @requests = []
    Excon.stub(host: "example.test") do |request|
      @requests << request
      response = HTTPContract.respond(request[:method].to_s.upcase, request[:path], request[:body])
      { status: response.status, body: response.body }
    end
  end

  def teardown
    Excon.unstub(host: "example.test")
    Excon.defaults[:mock] = @mock
    ENV[HTTPContract::SCENARIO_INDEX_VARIABLE] = @index
  end

  def test_preserves_each_selected_request
    HTTPContract.requests.each_with_index do |exchange, index|
      ENV[HTTPContract::SCENARIO_INDEX_VARIABLE] = index.to_s
      capture_io { ExconScenario.run("https://example.test") }

      assert_equal 1, @requests.length
      request = @requests.shift
      assert_equal exchange.method, request[:method].to_s.upcase
      assert_equal exchange.path, [request[:path], request[:query]].compact.join("?")
      assert_equal HTTPContract::USER_AGENT, request[:headers]["User-Agent"]
      if exchange.body
        assert_equal HTTPContract::CONTENT_TYPE, request[:headers]["Content-Type"]
        assert_equal exchange.body, request[:body]
      else
        assert_nil request[:headers]["Content-Type"]
        assert_nil request[:body]
      end
    end
  end
end
