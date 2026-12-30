# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

require_relative "test_helper"

class ClientTest < Minitest::Test
  BASE_URL = "http://127.0.0.1:1".freeze
  SCENARIO_INDEX = HTTP_CONTRACT::SCENARIO_INDEX_VARIABLE

  def test_drives_the_selected_request_through_the_supplied_sender
    sent = []
    sender = lambda do |method, url, body|
      target = url.delete_prefix(BASE_URL)
      sent << "#{method} #{target}"
      HTTP_CONTRACT.respond(method, target, body)
    end

    [
      "GET /users/123",
      "GET /users/456?fields=name&verbose=true",
      "POST /items",
      "GET /status/404",
      "GET /status/500"
    ].each_with_index do |expected, index|
      with_environment(SCENARIO_INDEX, index.to_s) do
        capture_io { HTTP_CONTRACT.drive("#{BASE_URL}/", sender) }
      end
      assert_equal [expected], sent.shift(sent.length)
    end
  end

  def test_rejects_an_index_that_selects_nothing
    [nil, "", "5", "-1", "01", "1\n", "one"].each do |index|
      with_environment(SCENARIO_INDEX, index) do
        error = assert_raises(HTTP_CONTRACT::ConfigurationError, index.inspect) do
          HTTP_CONTRACT.drive(BASE_URL, ->(*_arguments) { flunk "sent" })
        end
        assert_includes error.message, SCENARIO_INDEX
      end
    end
  end

  def test_compares_json_by_structure
    exchange = HTTP_CONTRACT.exchange_for("GET", "/users/123")
    response = HTTP_CONTRACT::Response.new(
      status: exchange.status,
      body: %({"name":"Alice",\n"id":123})
    )

    assert_nil HTTP_CONTRACT.verify(exchange, response)
  end

  def test_rejects_a_bad_status
    exchange = HTTP_CONTRACT.exchange_for("GET", "/users/123")
    response = HTTP_CONTRACT::Response.new(
      status: 500,
      body: exchange.response_body
    )

    error = assert_raises(HTTP_CONTRACT::ContractError) do
      HTTP_CONTRACT.verify(exchange, response)
    end
    assert_includes error.message, "answered 500"
  end

  def test_rejects_a_bad_json_body
    exchange = HTTP_CONTRACT.exchange_for("GET", "/users/123")
    response = HTTP_CONTRACT::Response.new(status: exchange.status, body: "<html>")

    error = assert_raises(HTTP_CONTRACT::ContractError) do
      HTTP_CONTRACT.verify(exchange, response)
    end
    assert_match(/\Anot JSON:/, error.message)
  end

  def test_rejects_the_wrong_json_structure
    exchange = HTTP_CONTRACT.exchange_for("GET", "/users/123")
    response = HTTP_CONTRACT::Response.new(
      status: exchange.status,
      body: '{"id":124,"name":"Alice"}'
    )

    assert_raises(HTTP_CONTRACT::ContractError) do
      HTTP_CONTRACT.verify(exchange, response)
    end
  end

  def test_rejects_a_blank_base_url_before_sending
    sent = false

    assert_raises(ArgumentError) do
      HTTP_CONTRACT.drive("  ", ->(*_arguments) { sent = true })
    end
    refute sent
  end
end
