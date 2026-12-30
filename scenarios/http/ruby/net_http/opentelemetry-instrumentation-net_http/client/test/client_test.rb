# frozen_string_literal: true

# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

require "minitest/autorun"
require_relative "../../../scenarios/client"

class NetHttpScenarioClientTest < Minitest::Test
  HTTPContract = OpenTelemetry::Conformance::HTTP

  Response = Struct.new(:code, :body)

  class FakeNetHTTP
    class << self
      attr_reader :instances

      def reset
        @instances = []
      end
    end

    attr_accessor :use_ssl
    attr_reader :host, :port, :requests, :starts

    def initialize(host, port)
      @host = host
      @port = port
      @requests = []
      @starts = 0
      self.class.instances << self
    end

    def start
      @starts += 1
      yield self
    end

    def request(request)
      @requests << request
      answer = HTTPContract.respond(request.method, request.path, request.body)
      Response.new(answer.status.to_s, answer.body)
    end
  end

  def setup
    FakeNetHTTP.reset
    @index = ENV.fetch(HTTPContract::SCENARIO_INDEX_VARIABLE, nil)
  end

  def teardown
    ENV[HTTPContract::SCENARIO_INDEX_VARIABLE] = @index
  end

  def run_scenario(index, base_url)
    ENV[HTTPContract::SCENARIO_INDEX_VARIABLE] = index.to_s
    capture_io { NetHttpScenario.run(base_url, http_class: FakeNetHTTP) }
  end

  def test_sends_the_selected_request_over_one_connection
    run_scenario(1, "https://example.test:8443")

    assert_equal 1, FakeNetHTTP.instances.length
    connection = FakeNetHTTP.instances.fetch(0)
    assert_equal "example.test", connection.host
    assert_equal 8443, connection.port
    assert_equal true, connection.use_ssl
    assert_equal 1, connection.starts
    assert_equal(
      ["/users/456?fields=name&verbose=true"],
      connection.requests.map(&:path)
    )
  end

  def test_sends_the_shared_headers_and_body
    HTTPContract.requests.each_index do |index|
      run_scenario(index, "http://example.test")
    end

    requests = FakeNetHTTP.instances.flat_map(&:requests)
    assert_equal HTTPContract.requests.length, requests.length
    requests.each do |request|
      assert_equal HTTPContract::USER_AGENT, request["User-Agent"]
    end

    post = requests.find { |request| request.method == "POST" }
    assert_equal HTTPContract::CONTENT_TYPE, post["Content-Type"]
    assert_equal '{"name": "widget"}', post.body

    requests.reject { |request| request.equal?(post) }.each do |request|
      assert_nil request["Content-Type"]
      assert_nil request.body
    end
  end

  def test_returns_helper_responses_for_error_statuses
    client = NetHttpScenario::Client.new(
      "http://example.test",
      http_class: FakeNetHTTP
    )

    response = client.request(
      "GET",
      "http://example.test/status/500",
      nil
    )

    assert_instance_of HTTPContract::Response, response
    assert_equal 500, response.status
    assert_equal '{"message": "status 500"}', response.body
  end
end
