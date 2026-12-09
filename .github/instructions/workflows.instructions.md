---
applyTo: ".github/workflows/**"
---

# GitHub workflows

## GitHub Pages

- A push triggers publication of the committed GitHub Pages site only if it targets `main`
  and changes `docs/**`. Keep `workflow_dispatch` available to republish without a docs change.

## Renovate autofix

- A Renovate autofix triggered by `workflow_run` may obtain write credentials only if the
  triggering run's `event` is `pull_request`, its `conclusion` is `failure`, its `actor.login` is
  `renovate[bot]`, and its `head_repository.full_name` matches `github.repository`. Checking the
  triggering actor excludes CI failures caused by the autofix bot's own pushes.

- Before obtaining write credentials, validate each applied Renovate autofix patch layer's
  staged diff against its input tree: the PR head for lockfiles and the post-lock tree for
  scenario `data.json`. Allow only content changes to existing allowlisted files with Git mode
  `100644` in the layer's input and staged trees; reject additions, deletions, renames, and
  type or mode changes.

## Ruby scenario caches

- When a `ruby/setup-ruby` step enables `bundler-cache` for a Ruby scenario, target the scenario
  package's Gemfile root (for example, with `working-directory`) so it caches the package-local
  `vendor/bundle` the launcher uses.
