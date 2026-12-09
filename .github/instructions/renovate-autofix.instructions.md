---
applyTo: ".github/**"
---

# Renovate autofix commits

- List the Git author email used for automated fixup commits to Renovate branches
  under `gitIgnoredAuthors` in `.github/renovate.json5`. This keeps Renovate from
  treating the fixups as manual edits that block updates or rebases.
