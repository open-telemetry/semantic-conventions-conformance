---
applyTo: "scenarios/database/java/**"
---

# Java database scenarios

- An `expected_violations` exemption for `instrumentation_scope_schema_url_missing`
  matches both the finding ID and the exact instrumentation scope name, so it
  cannot suppress missing schema URLs in other scopes.
