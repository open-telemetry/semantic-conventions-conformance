---
applyTo: "docs/assets/views/**"
---

# Dashboard views

- Distribution filter values match the report target's `label` exactly, not its
  `instrumentation_library` or shortened column heading. Several instrumentation packages
  can share one distribution label.

- Link dashboard attributes to their definitions at the registry pin used to score the
  displayed coverage, not the latest registry. If no definition URL can be resolved at that
  pin, render the attribute name as plain text.

- Dashboard view entry points document the indexed report input (`Data` from `../data.js`),
  what they return, and the format and nullability of any route `key`. The signal key is
  `${type}:${name}`, not the bare signal name.
