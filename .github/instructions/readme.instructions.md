---
applyTo: "**/README.md"
---

# READMEs

- A README explains the directory's purpose and what readers need to run, configure, or troubleshoot it.

- For internal behavior, document only what readers must do or what they can check to diagnose a failure.

- Do not add READMEs for individual conformance scenarios.

- Use the domain README to explain what the workloads exercise.

- Use the language or workspace README to explain how to run the workloads.

- Put any scenario-specific prerequisite or package choice beside the relevant command or comparison.

- A backend or shared workload that several scenarios use, such as a database backend, may have its own README. Put details that apply only to it there, not in a shared parent README.

- A parent README links to a more specific README only when its readers need that detail for a task the parent README covers.

- Do not restate recorded coverage or findings from `data.json` in READMEs.

- If an implementation choice needs an explanation, put it in a comment beside the relevant code or configuration.

- A README describes current behavior. Why a fix replaced an earlier approach, and what used to go wrong, belong in the pull request description.
