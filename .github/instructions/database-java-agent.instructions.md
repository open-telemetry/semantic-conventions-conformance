---
applyTo: "scenarios/database/java/**"
---

# Java-agent database scenarios

- An `expected_violations` exemption for an incidental `instrumentation_scope_schema_url_missing`
  finding in a Java-agent scenario matches both the finding ID and the specific instrumentation
  scope name, so it cannot hide gaps in the instrumentation under test.
