---
applyTo: ".github/workflows/**"
---

# Workflows

## Pages

- Push-triggered Pages publishing runs only on pushes to `main` that change
  files matching `docs/**`. Keep `workflow_dispatch` available without a matching
  path change.

## Renovate autofix

- Before write-back, validate each layer against its input tree: lockfiles
  against the PR head and `data.json` against the post-lockfile tree. Accept only
  `M` entries on the layer's allowlist with both old and new modes `100644`.

- Beside the condition of any Renovate autofix job that can push, explain that
  its `workflow_run` gate verifies origin before write-back by accepting only
  failed, same-repository `pull_request` runs from `renovate[bot]`. Note that
  excluding runs from the autofix bot's own pushes prevents a repair loop.

## Ruby scenarios

- Frozen Ruby scenario jobs use `ruby/setup-ruby`'s Bundler cache with
  `working-directory` set to the package root containing the selected `Gemfile`
  and committed `Gemfile.lock`, not a parent directory. This populates the
  `vendor/bundle` used by the launcher. Relock jobs are exempt because a frozen
  install can reject the stale lockfile they need to repair.
