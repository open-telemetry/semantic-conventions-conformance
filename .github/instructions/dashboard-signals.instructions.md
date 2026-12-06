---
applyTo: "docs/assets/**"
---

# Dashboard signal declarations

- The dashboard rejects a report when two runners declare different kinds for the same span
  name, even when the attributes agree, rather than indexing a separate signal for each kind.
