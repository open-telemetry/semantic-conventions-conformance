---
applyTo: ".github/workflows/**,tools/database/runner/tests/**"
---

# Java project-discovery tests

- Database project-discovery tests that invoke real Gradle builds run only when
  `OTEL_CONFORMANCE_TEST_JAVA_DISCOVERY=1`.

- Pull request CI runs the Gradle-backed project-discovery tests in a dedicated
  Linux step with Java and Gradle available. The general test step skips them.
