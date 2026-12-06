---
applyTo: ".github/copilot-instructions.md,.github/instructions/**/*.instructions.md"
---

# Writing repository instructions

## Rule content

- State what must be true of the code, tests, configuration, or documentation. That includes
  compatibility guarantees across releases. Include a short step in the same bullet only if it
  gives the reader a non-obvious way to meet or check the rule.

- Base new rules and substantive rule changes on a concrete case where the existing guidance
  is missing, ambiguous, or leads to the wrong result.

- In the PR description for a new or substantively changed rule, cite the concrete case and
  explain what someone following the new guidance would do differently.

- State each requirement once.

- Add examples only when needed to make the rule clear.

- Do not restate requirements enforced by pull request CI. If CI checks only part of a
  requirement, document only what can still be wrong when the checks pass.

## Rule layout

- Each requirement that can be violated and fixed independently has its own top-level `-` bullet.

- Keep a rule's conditions, exceptions, rationale, and examples in the same bullet so it makes
  sense on its own. Prefer a short qualifier when it fits. Indent continuation paragraphs,
  nested lists, tables, and code fences by two spaces.

- Use headings to group related rules or guidance that needs more space.

- If a file needs a scope note, put it in one plain paragraph immediately below the `#` title,
  without a separate heading. Use the note to say where the file's rules apply, not to state
  individual requirements.
