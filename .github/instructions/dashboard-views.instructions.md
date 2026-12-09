---
applyTo: "docs/assets/views/**"
---

# Dashboard views

- At each exported view function's declaration, document parameter and return
  shapes, including which values can be `null` and any required string formats
  such as `${type}:${name}` for signal keys.

- In coverage views, link registry attribute names to their definitions at the
  semantic-convention pin used to compute the displayed coverage. If no definition
  URL can be resolved at that pin, show the name as plain text.

## Heatmaps

- Compare the selected distribution to the full `target.label`, not to an
  instrumentation package name or a shortened column caption. Targets with the
  same label match even if their instrumentation packages differ.

- Give each heatmap column group a visually distinct language heading even if
  only one language is visible. A mention in the caption does not replace the heading.
