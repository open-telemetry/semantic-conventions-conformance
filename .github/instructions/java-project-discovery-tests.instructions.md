---
applyTo: ".github/workflows/**,tools/database/runner/tests/**"
---

# Java project-discovery tests

- Database project-discovery tests that invoke real Gradle builds are skipped unless `OTEL_CONFORMANCE_TEST_JAVA_DISCOVERY=1`.

- Pull request CI must run the real Gradle project-discovery tests on Linux after setting up Java and Gradle. The default test step skips them, so use a dedicated step with `OTEL_CONFORMANCE_TEST_JAVA_DISCOVERY=1`.
