---
applyTo: "tools/php/**"
---

# Composer path package pins

- PHP `check-lock` treats path-package entries in `require` and `require-dev` as Composer constraints. Compare a requirement directly with its `options.versions` pin only for an unadorned branch name such as `dev-main`; leave ranges, alternatives, and constraints with references (`#`) or stability flags (`@`) to Composer during `install`.

- PHP `check-lock` requires each path package's version in `composer.lock` to match its `options.versions` pin. A requirement that accepts both versions does not make a mismatched lock current.
