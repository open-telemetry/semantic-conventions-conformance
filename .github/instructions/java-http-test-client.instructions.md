---
applyTo: "tools/http/test-client/java/src/main/java/io/opentelemetry/conformance/http/**"
---

# Java HTTP test client

- In response diagnostics, render a null `response.body()` explicitly (for
  example, as `"null"`) before normalizing or truncating the body. Handle null
  in the formatter without changing validation or masking a mismatch with a
  `NullPointerException`.
