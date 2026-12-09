# OpenTelemetry Semantic Conventions Conformance

Does an instrumentation actually emit what the semantic conventions say it
should? This repo answers that the same way for every library, every
implementation and every language: run a small program that exercises the
library, collect what it emits through
[Weaver live-check](https://github.com/open-telemetry/weaver), and check it
against expectations declared in YAML.

| | |
| --- | --- |
| [`tools/runner/`](tools/runner) | the runner. Generic — it carries no semantic conventions of its own |
| [`tools/gen-ai/`](tools/gen-ai) | what makes a run a *GenAI* run: the registry pin, the advice policies, and a mock LLM server so scenarios are deterministic without cassettes |
| [`tools/database/`](tools/database) | what makes a run a *database* run: the upstream registry pin, database span classification, and ephemeral database backends |
| [`tools/http/`](tools/http) | the same for HTTP: the upstream registry pin, and the test client that drives both sides of the domain |
| [`tools/browser/runner/`](tools/browser/runner) | the browser event registry pin, independent of the HTTP domain |
| [`tools/python/`](tools/python) | the launcher a Python scenario runs under when programmatic configuration is needed for a scenario |
| [`tools/java/`](tools/java) | what every JVM scenario shares, in any domain: the launcher that builds and runs one, the Gradle convention plugins, and the SDK bootstrap |
| [`tools/js/`](tools/js) | what every Node scenario shares: the launcher that installs a build, and the SDK bootstrap |
| [`tools/ruby/`](tools/ruby) | what every Ruby scenario shares: the launcher that installs and runs its locked bundle, plus scenario lifecycle and SDK helpers |
| [`tools/dotnet/`](tools/dotnet) | what every .NET scenario shares: the launcher that builds and runs one, the shutdown protocol every scenario needs, and the SDK bootstrap the ones measuring library instrumentation own |
| [`tools/php/`](tools/php) | what every PHP scenario shares: the portable Composer and built-in-server launcher, plus environment support |
| [`tools/go/`](tools/go) | what every Go scenario shares: the launcher that builds and runs a scenario, the shutdown protocol, and the SDK bootstrap |
| [`tools/obi/`](tools/obi) | what every OBI scenario shares, in any language: the launcher that holds the scenario process until OpenTelemetry eBPF Instrumentation is attached, and the OBI configuration |
| [`tools/report/`](tools/report) | the aggregator that joins every scenario's `data.json` into the one report the site reads |
| [`scenarios/gen-ai/`](scenarios/gen-ai) | the GenAI scenarios and the coverage they produce |
| [`scenarios/database/`](scenarios/database) | the database scenarios and the coverage they produce |
| [`scenarios/http/`](scenarios/http) | the HTTP scenarios and the coverage they produce |
| [`scenarios/browser/`](scenarios/browser) | the browser scenarios and the coverage they produce |
| [`docs/`](docs) | the static site over that report, published to GitHub Pages |

From the repository root, run the install command for your domain in a Python
virtual environment. Each command includes the shared runner.

| Domain setup guide | Runner install command |
| --- | --- |
| [Database](scenarios/database/README.md#running-a-package) | `pip install -e tools/runner -e tools/database/runner` |
| [GenAI](scenarios/gen-ai/README.md) | `pip install -e tools/runner -e tools/gen-ai/mock-server -e tools/gen-ai/runner` |
| [HTTP](scenarios/http/README.md#running-one) | `pip install -e tools/runner -e tools/http/runner -e tools/http/mock-server -e tools/http/test-client/python` |
| [Browser](scenarios/browser/js/README.md#running) | `pip install -e tools/runner -e tools/browser/runner` |

Follow the [runner guide](tools/runner/README.md) for Weaver and the linked
domain guide for runtime and launcher setup. Then run the conformance
directory; `runner:` in its `conformance.yaml` selects the wrapper:

```sh
otel-conformance path/to/directory --report-only
```

What every scenario currently emits is published at
[open-telemetry.github.io/semantic-conventions-conformance](https://open-telemetry.github.io/semantic-conventions-conformance/).

## Maintainers

- [Christophe Kamphaus](https://github.com/kamphaus), Independent
- [Jay DeLuca](https://github.com/jaydeluca), Grafana Labs
- [Josh Suereth](https://github.com/jsuereth), Google
- [Liudmila Molkova](https://github.com/lmolkova), Google
- [Trask Stalnaker](https://github.com/trask), Microsoft

For more information about the maintainer role, see the [community repository](https://github.com/open-telemetry/community/blob/main/guides/contributor/membership.md#maintainer).

## Approvers

- None

For more information about the approver role, see the [community repository](https://github.com/open-telemetry/community/blob/main/guides/contributor/membership.md#approver).
