---
applyTo: ".github/workflows/**"
---

# Python CI interpreter selection

- Python conformance jobs that provision a default interpreter and let uv download compatibility interpreters prefer the job-provisioned interpreter for scenarios that support it, for example with `UV_PYTHON_PREFERENCE=system`. Managed interpreters remain available for scenarios that need a fallback.
