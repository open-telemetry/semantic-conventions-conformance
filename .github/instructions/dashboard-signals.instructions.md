---
applyTo: "docs/assets/**"
---

# Dashboard assets

## Dashboard signal declarations

- When different runners declare the same span name with different span kinds, the dashboard fails to load the report instead of treating them as separate signals.

## Heatmaps

- Every heatmap column label includes the target's distribution, even when only
  one implementation is visible or another language uses the same library name.
  Side qualifiers may depend on whether the visible targets mix sides.

- A pinned heatmap control bar spans the full viewport width so table content
  cannot show beside it.

- Heatmap headers stick when the browser supports CSS view timelines and
  animation ranges and the header is at most one-third of the viewport height.
  Otherwise they scroll away with the page. A sticky header stays fully visible
  below all pinned controls even when filter rows expand or wrap, stays visible
  and aligned with its columns during horizontal scrolling, and stops sticking
  at the last row.

## Pickers

- A picker trigger's accessible name identifies what it selects and the current
  choice without relying on a nearby heading. With no selection, it prompts the
  user to choose that item type.

- Document shared pickers as passing the chosen value to `onPick`; any navigation
  belongs to the calling view.

## Disclosures

- Apply any line-length cap for expanded prose to the prose, not the enclosing
  disclosure, so the summary can use the available width.

## Data format

- In dashboard code that documents `docs/data/conformance.json`, point to
  `tools/report/src/conformance_report/_types.py` for the aggregate schema. A
  scenario's `data.json` is a report input, not the schema.
