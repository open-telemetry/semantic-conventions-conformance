---
applyTo: "**/README.md"
---

# READMEs

- A README explains the directory's purpose and what readers need to run, configure, or troubleshoot it.

- For internal behavior, document only what readers must do or what they can check to diagnose a failure.

- Do not add READMEs for individual conformance scenarios.

- Use the domain README to explain what the workloads exercise.

- Use the language or workspace README to explain how to run the workloads.

- Document the common run command once. Show a package-specific command only
  when the package needs different setup, flags, or arguments other than its path.

- State scenario-specific prerequisites that readers must meet and package
  choices beside the relevant command or comparison, without repeating them
  in background prose.

- A backend or shared workload that several scenarios use, such as a database backend, may have its own README. Put details that apply only to it there, not in a shared README.

- Do not restate recorded coverage or findings from `data.json` in READMEs.

- If an implementation choice needs an explanation, put it in a comment beside the relevant code or configuration.

- A README describes current behavior. Why a fix replaced an earlier approach, and what used to go wrong, belong in the pull request description.
