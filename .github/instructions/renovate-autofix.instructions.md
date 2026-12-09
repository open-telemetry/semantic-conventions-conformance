---
applyTo: ".github/**"
---

# Renovate autofix commits

- Autofix commits written back to Renovate PR branches use a Git author email listed in
  `.github/renovate.json5` under `gitIgnoredAuthors`. Renovate matches the commit author email,
  not the account authenticating the push.
