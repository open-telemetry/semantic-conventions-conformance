---
applyTo: "docs/assets/**"
---

# Dashboard assets

## Dashboard signal declarations

- When different runners declare the same span name with different span kinds, the dashboard fails to load the report instead of treating them as separate signals.

## Heatmaps

- Heatmap column labels include the shortened distribution name, subject to normal ellipsis
  truncation, even when only one column is visible and regardless of whether a library in
  another language has the same name. The side qualifier may still depend on whether the
  visible columns mix sides.

- Filter controls do not cover pinned heatmap column labels, even when active-filter chips are
  visible or `More filters` is expanded. Pinning is not required for headers taller than
  one-third of the viewport height or in browsers that lack CSS view timeline or animation
  range support.

## Choice pickers

- A dashboard choice picker's button has an accessible name that identifies what it selects
  and the current choice, including any displayed type badge that distinguishes the choice.
  With no selection, the name prompts for what to choose even if the field label is not visible.

## Aggregate report definitions

- Dashboard definitions that mirror the aggregate report point to the owning Python definition:
  `tools/report/src/conformance_report/_types.py` for output types and `SCORED_LEVELS` in
  `tools/report/src/conformance_report/_aggregate.py` for which requirement levels count toward
  coverage. Per-scenario `data.json` files are inputs, not the dashboard schema.
