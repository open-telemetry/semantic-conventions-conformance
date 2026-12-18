/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */
package io.opentelemetry.conformance.http;

import static java.util.Objects.requireNonNull;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.opentelemetry.conformance.http.HttpContract.Exchange;
import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import java.util.List;
import org.junit.jupiter.api.Test;

class HttpContractTest {

  @Test
  void itIsReadFromTheFileEveryLanguageReads() {
    assertFalse(HttpContract.exchanges().isEmpty());
  }

  @Test
  void theCombinedExchangesAreCachedWithTheContract() {
    assertSame(HttpContract.exchanges(), HttpContract.exchanges());
  }

  @Test
  void everyExchangeHasADescription() {
    assertTrue(
        HttpContract.exchanges().stream().map(Exchange::description).noneMatch(String::isBlank));
  }

  @Test
  void readinessIsNotMeasured() {
    List<Exchange> requests = HttpContract.requests();

    assertTrue(HttpContract.exchanges().stream().anyMatch(Exchange::readiness));
    assertTrue(requests.stream().noneMatch(Exchange::readiness));
    assertEquals(HttpContract.exchanges().size() - 1, requests.size());
  }

  @Test
  void aContractWithoutScenariosSaysSo() {
    ByteArrayInputStream contract =
        new ByteArrayInputStream("readiness: {}\n".getBytes(StandardCharsets.UTF_8));

    IllegalStateException failure =
        assertThrows(IllegalStateException.class, () -> HttpContract.load(contract));

    assertTrue(requireNonNull(failure.getMessage()).contains("declares no scenarios"));
  }

  @Test
  void eachOrdinalSelectsOneIndependentRequest() {
    for (int index = 0; index < HttpContract.requests().size(); index++) {
      assertEquals(HttpContract.requests().get(index), HttpContract.request(index));
    }
    assertThrows(IllegalArgumentException.class, () -> HttpContract.request(-1));
    assertThrows(
        IllegalArgumentException.class, () -> HttpContract.request(HttpContract.requests().size()));
  }

  @Test
  void aScenarioIndexThatIsNotSetSaysSo() {
    IllegalStateException failure =
        assertThrows(IllegalStateException.class, HttpContract::scenarioRequest);

    assertEquals(HttpContract.SCENARIO_INDEX_VARIABLE + " is not set", failure.getMessage());
  }

  @Test
  void lookupIgnoresQueriesOnTheTargetAndExchangePath() {
    Exchange plain = HttpContract.exchange("GET", "/users/456").orElseThrow();
    Exchange withQuery = HttpContract.exchange("GET", "/users/456?fields=other").orElseThrow();

    assertEquals("/users/456?fields=name&verbose=true", plain.path());
    assertEquals("/users/456?fields=name&verbose=true", withQuery.path());
  }

  @Test
  void theMethodIsPartOfTheLookup() {
    assertTrue(HttpContract.exchange("DELETE", "/items").isEmpty());
  }

  @Test
  void anUnknownPathDescribesNoExchange() {
    assertTrue(HttpContract.exchange("GET", "/nope").isEmpty());
  }

  @Test
  void theBodyThatArrivedIsWhatIsEchoed() {
    Exchange items = HttpContract.exchange("POST", "/items").orElseThrow();

    assertEquals(
        "{\"created\": true, \"payload\": {\"name\": \"widget\"}}",
        items.renderResponseBody("{\"name\": \"widget\"}"));
  }

  @Test
  void aRequestThatCarriedNoBodyEchoesAnEmptyObject() {
    Exchange items = HttpContract.exchange("POST", "/items").orElseThrow();

    assertEquals(items.renderResponseBody(null), items.renderResponseBody(""));
    assertEquals("{\"created\": true, \"payload\": {}}", items.renderResponseBody(null));
  }
}
