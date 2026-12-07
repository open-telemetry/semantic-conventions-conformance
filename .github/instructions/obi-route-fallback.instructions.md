---
applyTo: "tools/obi/**"
---

# OBI route fallback

- Shared OBI route guidance distinguishes discovered framework templates from path guesses that happen to produce the same string. With `unmatched: unset` and no known route, server spans omit `http.route`, client spans omit `url.template`, and both use method-only names; the pinned release still emits `http.route` on server metrics.
