---
applyTo: ".github/copilot-instructions.md,.github/instructions/**/*.instructions.md"
---

# Writing repository instructions

## Rule content

- State what must be true of the code, tests, configuration, or documentation. That includes
  compatibility guarantees across releases. Most rules don't need steps. Include a short step in
  the same bullet only if it gives the reader a non-obvious way to meet or check the rule.

- Base new rules and substantive rule changes on a concrete case where the existing guidance
  is missing, ambiguous, or leads to the wrong result.

- A PR description for a new or substantively changed rule cites the concrete case the rule
  addresses and explains what someone following the new guidance would do differently.

- Do not restate requirements enforced by pull request CI. If CI checks only part of a
  requirement, document only what can still be wrong when the checks pass.

- Add examples only when needed to make a rule clear.

## Rule structure

- State each requirement once.

- Each requirement that can be violated and fixed independently has its own top-level `-` bullet.

- Keep a rule's conditions, exceptions, rationale, and examples in the same bullet so it makes
  sense on its own. Prefer a short qualifier over a new paragraph or rule. Indent continuation
  paragraphs, nested lists, tables, and code fences by two spaces.

- Use headings to group related rules and give longer guidance its own section. For example,
  `Validation` can group checks with several steps.

- If a file needs a scope note, put it in one plain paragraph immediately below the `#` title,
  without a separate heading. Use the note to say where the file's rules apply, not to state
  individual requirements.
