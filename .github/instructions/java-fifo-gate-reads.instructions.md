---
applyTo: "tools/java/scenario-support/src/main/java/io/opentelemetry/conformance/scenario/**"
---

# Java FIFO gate reads

- Java scenario gate readers use sequential reads through EOF without seeking on the FIFO. On Java 21, file-stream `readAllBytes()` can seek internally and fail with `Illegal seek`.
