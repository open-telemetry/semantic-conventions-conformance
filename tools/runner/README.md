# opentelemetry-conformance

Runs scenario programs, collects what they emit through
[Weaver live-check](https://github.com/open-telemetry/weaver), and checks it
against expectations declared in YAML. It carries no semantic conventions of
its own — you tell it which registry and policies to validate against.

Not on PyPI yet — install it from a checkout: `pip install -e tools/runner`.
A Python scenario also wants [`tools/python`](../python), the launcher its
`run` command names.

Install the Weaver release pinned in `src/opentelemetry/conformance/versions.env`.
Other versions produce a warning because findings can differ. The runner
handles both the legacy report returned by `/stop` and the separate
`/report` and `/shutdown` endpoints introduced in Weaver 0.27.

The full test suite requires Weaver on `PATH`. Registry fetch and
model-resolution failures fail the tests. A cached registry pin can be reused
offline; an uncached pin needs network access.

A *wrapper* supplies those for one set of conventions;
[`gen-ai/runner`](../gen-ai/runner) is one. A directory names the wrapper it
wants and everything else follows from that.

## A conformance directory

A scenario is a plain program — exercise the library, end — sitting next to a
`conformance.yaml` that says how to run each one and what it must produce. No
providers, no test framework, and usually nothing about telemetry at all: it
runs in its own process under whatever agent the `run` command names.

```python
# inference.py
from openai import OpenAI

OpenAI().chat.completions.create(
    model="gpt-4o-mini",
    messages=[{"role": "user", "content": "Say this is a test"}],
)
```

That the scenario says nothing about instrumentation is what lets the same
program run against several implementations of it.

Which implementation *this* directory is, then, is the one thing the programs
can't say. Three keys say it:

```yaml
# which conventions to check against, by the name of the wrapper that knows
runner: genai-conformance
# what the scenarios exercise
instrumented_library: openai
# what is under test
instrumentation_library: opentelemetry-instrumentation-genai-openai
```

All three are declared rather than read off the directory layout: the runner
never reads a path for meaning, so a directory is a slug, and a data file that
travels out of its checkout still says what produced it. `runner:` is optional
— leave it out to run against a registry passed on the command line; see
[wrapping it](#wrapping-it-for-your-repo).

Use the same `instrumented_library` across implementations that exercise the
same library so the dashboard compares them as peers.

**Write one scenario per thing you want to know about** — one operation, one
code path. A scenario that exercises everything can only tell you that
*something* is wrong; ten small ones tell you which one.

## Running the scenarios

Every scenario names the command that runs it. The runner tells it where to
export through the environment — OTLP endpoint, protocol, metric interval — so
anything that reads standard OpenTelemetry configuration works. For Python
that is `opentelemetry-instrument`, the zero-code agent:

```yaml
scenarios:
  inference:
    run: opentelemetry-instrument python inference.py
  checkout:
    run: node --require @opentelemetry/auto-instrumentations-node/register checkout.js
```

Zero-code loads every instrumentation it finds installed, so a scenario's
environment should hold only the one under test — otherwise spans nobody
declared show up and fail the run. That is a feature: it's also how one
library gets compared across implementations, by changing only what's
installed.

Which means the run command should build that environment rather than assume
it. In Python, `uv run --project .` syncs a `.venv` beside the directory's
`pyproject.toml` and runs inside it:

```yaml
run: uv run --project . opentelemetry-instrument python inference.py
```

The runner uses OTLP/gRPC unless the package selects OTLP/HTTP protobuf:

```yaml
otlp_protocol: http/protobuf
```

The only accepted values are `grpc` and `http/protobuf`. The runner sets
`OTEL_EXPORTER_OTLP_ENDPOINT` and `OTEL_EXPORTER_OTLP_PROTOCOL`, and removes
their traces, metrics, and logs counterparts from the scenario process
environment. For HTTP, SDK exporters append their standard `/v1/traces`,
`/v1/metrics`, and `/v1/logs` paths to Weaver's OTLP/HTTP endpoint. Weaver
does not accept gzip, so the runner also sets
`OTEL_EXPORTER_OTLP_COMPRESSION=none`.

Installing into whatever environment happened to be active instead — the
runner's own, say — puts every implementation in one environment, which is
exactly the case above.

A directory can also declare one `setup` command, run once before any
scenario:

```yaml
setup: ./build-fixtures.sh
```

`setup` gets no OTLP endpoint, so whatever it emits stays invisible to the
checks. Use it for building something the scenarios need, or prep API calls —
creating an assistant, seeding a store — that shouldn't count toward any
scenario's expectations. A non-zero exit stops the session. Dependencies
belong in the run command's own environment, per above, not here.

## Driving a run

From the command line:

```sh
otel-conformance path/to/directory --registry …/model --policies …/policies
otel-conformance path/to/directory --scenario inference   # just this one
```

Weaver startup waits up to 120 seconds for `/health` to return HTTP 200,
including time spent resolving registry dependencies. Set
`OTEL_CONFORMANCE_WEAVER_STARTUP_TIMEOUT` to a finite positive number of seconds
to change that limit:

```sh
OTEL_CONFORMANCE_WEAVER_STARTUP_TIMEOUT=240 otel-conformance path/to/directory
```

Weaver inactivity and shutdown use whole seconds. Set
`OTEL_CONFORMANCE_WEAVER_INACTIVITY_TIMEOUT` (default 300) and
`OTEL_CONFORMANCE_WEAVER_STOP_TIMEOUT` (default 120) to positive integers.
Fractional values produce a warning and leave the default in effect.

Each health request is limited to one second or the remaining startup time,
whichever is smaller. Startup uses one process; a timeout or an unexpected
exit raises an error with Weaver's logs and cleans up the process.

Each scenario prints one line — green `✔`, yellow `▲` for a violation under
`--report-only`, red `✖` — with the findings under it. Colour follows
`NO_COLOR`/`FORCE_COLOR` and is off when stdout isn't a terminal.

Or as a library, when you want the results rather than an exit code:

```python
with conformance_session(directory) as session:
    report = session.run("inference")
    print(report.failures)
```

Anything the scenario got wrong — a mismatch, a crash, a command that won't
start or overruns — lands in `report.failures` rather than raising, and what
it emitted that departs from the conventions lands in `report.violations`,
kept apart because callers weigh the two differently. The weaver report is
written out before anything is checked. (Problems with the harness itself
still raise: an unknown scenario name, a registry that won't load, a missing
`weaver` binary.) Deciding what a finding means is the caller's job, which is
what makes two things easy:

- **Collecting data without failing.** Run everything and report semconv
  violations as warnings — `--report-only`. Useful for measuring attribute
  coverage across a whole repo, or for checking implementations you don't own.
  It only softens `report.violations`; a scenario that crashed, missed a
  declared span or broke `--data-command` still exits 1, because then there is
  nothing to measure.
- **Bringing up a new scenario.** Declare it with no expectations, run it,
  read the dumped report, and write the expectations from what you see.

A run writes two things, configured independently: one raw weaver report per
scenario under `--report-dir`, and one reduction over the whole run to
`--data-file` (`data.json` in the directory by default, and committed).

A scenario's report is replaced each time that scenario runs, and left alone
otherwise — so running one scenario doesn't discard what the others last
reported. The default path sits inside the conformance directory, so sibling
implementations, which run the same scenario names, don't collide — and so a
run lands in the same place however it was invoked:

```
<conformance directory>/output/weaver-reports/<scenario>.json
```

`pytest` writes to the same places. A repo that runs conformance as tests can
keep all of it in one ignored folder instead, with a subfolder for each
conformance directory:

```sh
pytest tests/conformance --conformance-output-dir .conformance
```

Paths under the output folder are relative to where you run pytest. For
example, running from the repository root with `--rootdir=package-a` and
`--conformance-output-dir .conformance` puts the data for
`package-a/tests/conformance` in `.conformance/package-a/tests/conformance/data.json`.

The reduction is the coverage this package computes — for each span a scenario
declares, the attributes it actually carried, plus the metrics and events
seen, plus what weaver said about them:

```json
{
  "spans": [
    {
      "match": {"attributes": {"gen_ai.operation.name": "chat"}},
      "attributes": ["gen_ai.input.messages", "…"]
    }
  ],
  "metrics": ["gen_ai.client.operation.duration"],
  "events": [],
  "findings": [
    {
      "id": "genai_expected_attribute_missing",
      "message": "Span 'chat gpt-4o-mini' … is missing expected attribute 'server.address'",
      "signal_type": "span",
      "signal_name": "chat gpt-4o-mini",
      "context": {"missing_attribute": "server.address", "operation": "chat"}
    }
  ]
}
```

Each span entry pairs a `match` — written the way the scenario declared it —
with the attributes the spans it selected carried.

`findings` is every
violation weaver reported over it, deduplicated on id, message, context and
the signal it was reported on. Weaver's lesser advice — `improvement`,
`information` — is left out: it says what could be better, not what an
implementation got wrong. `signal_type` and `signal_name` say which signal
weaver was looking at — `span`, `metric` or `log`, an event being a log record
— including when the advice was about one of its attributes; a field weaver
reported nothing for is left out, as it is for advice about the resource. The same
gap on the same signal a hundred times is one entry — how often a run tripped
over it says more about the traffic than about the implementation — while the
same gap on two signals is two, because an implementation can fix one and
leave the other.

A name no registry defines is usually the implementation's own, so it isn't a
finding. A reduction against a registry lists it with the signal that carried
it. A name on a span's event is listed with the span. Spans that match no
registry span type, or carry none of the attributes their type declares, share
one entry, `unclassified spans`, which lists only such names.

A name in a namespace the registry or one of its dependencies uses, such as
`gen_ai.made_up`, is still a finding. It is recorded as `extends_namespace`,
because semantic conventions may use the same name for something else later. The
naming guide [advises application developers](https://opentelemetry.io/docs/specs/semconv/general/naming/#recommendations-for-application-developers)
not to use such a namespace for their company's or application's own attributes.
The runner goes further and checks every attribute, metric and event.

Diff it to notice an attribute quietly disappearing. `--data-command` replaces
it when you want a different shape.

## Expectations

Expectations are optional — declare them when you want the run to be strict
about what a scenario produces, which is what turns it from a smoke test into
a check:

```yaml
instrumented_library: openai
instrumentation_library: opentelemetry-instrumentation-genai-openai

env:
  OPENAI_BASE_URL: ${MOCK_SERVER_URL}/v1
  OPENAI_API_KEY: test_openai_api_key

scenarios:
  inference:
    run: opentelemetry-instrument python inference.py
    spans:
      - match:
          attributes:
            gen_ai.operation.name: chat
        expect:
          count: 1
    metrics:
      - gen_ai.client.operation.duration
    events: []

  tool_calling:
    run: opentelemetry-instrument python tool_calling.py
    spans:
      - match:
          attributes:
            gen_ai.operation.name: chat
        expect:
          count: 2
      - match:
          attributes:
            gen_ai.operation.name: execute_tool
        expect:
          count: 2
          attributes:
            gen_ai.tool.name:
              distinct: 2
```

### Instrumentation scope

Every instrumentation scope observed in a scenario must have a non-empty
`name` and `schema_url`. Known gaps can be declared through
`expected_violations`:

```yaml
expected_violations:
  - id: instrumentation_scope_schema_url_missing
    reason: Link to the instrumentation issue tracking the missing schema URL.
```

Top-level expected violations apply across the package. Put the declaration
under one scenario when that scenario must produce the finding.

The default checks apply to every emitted scope, including scopes from SDK and
dependency instrumentations.

`expected_violations` can accept a known gap in a strict run, but the finding
remains in `data.json`. For findings on an unrelated infrastructure scope,
use a Weaver filter that matches the exact instrumentation scope name.
The [shared Java configuration](../java/weaver.toml) has an example for the
OTLP exporter scope.

Exact checks belong to a matched signal because one package can emit telemetry
from several scopes:

```yaml
spans:
  - match:
      attributes:
        gen_ai.operation.name: chat
    expect:
      count: 1
      instrumentation_scope:
        name: opentelemetry.instrumentation.genai.openai
        version: {present: true}
        schema_url: https://opentelemetry.io/schemas/1.37.0
```

A string value is matched exactly. `{present: true}` or `{present: false}`
checks whether `name`, `version`, or `schema_url` is set without fixing its
value. Fields omitted from a matched signal still receive the default `name`
and `schema_url` checks. `version` is unchecked unless declared.
Explicit field expectations override defaults only for matching spans. Other
spans retain the defaults, even when they share the same scope.

Each entry has two halves, declared separately so an attribute used to *find*
a span never reads like one being *checked* on it. `match` selects by
attribute value, span `kind`, or exact span `name`, such as
`match: {name: Execute statement}`. `expect` then asserts over what it selected:
`count` is exact. Once any entry asserts a `count`, a span no entry selects is
recorded as a `contract_undeclared_span` finding with context
`{scenario, kind, name}`, handled like the semantic findings below.
A `match` without `expect` allows matching spans without requiring them.

Under `expect.attributes`, give each attribute name either an exact value or
a mapping with one check. In block YAML, indent `present` or `distinct`
under the attribute name.

| value or check | holds when |
| --- | --- |
| exact value, e.g. `true` | every selected span carries the attribute with that value |
| `present: true` | every selected span carries it, whatever the value (`false`: none does) |
| `distinct: 2` | across the selected spans the attribute took exactly 2 different values |

In the `tool_calling` scenario above, `distinct: 2` under `gen_ai.tool.name`
requires the two `execute_tool` spans to name different tools, without
pinning down which.

Assert an attribute's expected value when the scenario determines it.
Use `present: true` when you only need to check that the attribute is set.

Use `expect.semantic_conventions` for attribute requirements that should become
conformance findings:

```yaml
expect:
  count: 1
  semantic_conventions:
    db.response.status_code: WRONGTYPE
```

It accepts the same matchers as `attributes`, with exact value types. Findings
use `contract_attribute_mismatch` and context `{attribute_key, scenario, match}`,
where `match` is the expectation's full selector. A declaration naming one
selection does not suppress a gap on another.
They persist in `data.json`, respect `expected_violations`, and fail strict
runs. `--report-only` tolerates them. Counts, workload failures, and
undeclared mismatches under `expect.attributes` fail in both modes.
Raw reports keep runner findings under
`contract_checks`, separate from Weaver samples. When a span name ends in the
runtime endpoint the runner injected, both runner and Weaver findings name it
with the port variable, such as `LPUSH 127.0.0.1:${DATABASE_PORT}`. A Weaver
message that quotes the span name gets the same name. A rerun on another port
leaves `data.json` unchanged.

`db.namespace: {if_present: FREE}` checks an optional attribute's value without
requiring its presence. An emitted value rejected by Weaver still produces a
finding. Ordinary `attributes` do not accept this matcher.

`spans`, `metrics` and `events` follow the same rule. A key you leave out is
**not checked** — a scenario with no expectations only has to run cleanly. A
key you write fails the run when anything declared is missing. Extra metrics
and events are recorded as `contract_undeclared_metric` and
`contract_undeclared_event` findings, including when the list is empty, so
`events: []` records every emitted event. Extra spans follow the `count` rule
above.

Assert [SDK self-observability metrics](https://opentelemetry.io/docs/specs/otel/self-observability/#sdk-self-observability-metrics)
only in dedicated SDK scenarios that deliberately exercise the behavior those
metrics describe.

Several implementations can share telemetry expectations while keeping their
commands and configuration local. A named contract's only top-level key is
`scenarios`; each scenario may declare `spans`, `metrics` and `events`, but not
`run` or environment:

```yaml
scenario_contract: ../../contracts/http-client.yaml

scenarios:
  client:
    run: node client.js
```

The local scenario is merged over the contract by field, so it can replace one
expectation when an implementation intentionally has a different contract.
Relative paths start at the directory containing `conformance.yaml`.

A domain contract can instead use a `scenarios` list. Every entry must have
exactly `description`, a non-empty domain-owned `action` mapping, and a generic
`expect` mapping. Other contract fields are domain-owned metadata and ignored
by the generic runner:

```yaml
description: Shared HTTP client requests.
protocol: http
scenarios:
  - description: Sends one request.
    action:
      request: {method: GET, path: /items}
    expect:
      spans:
        - match: {kind: CLIENT}
          expect: {count: 1, attributes: {url.full: {present: true}}}
      events: []
```

The package declares one command template for the list:

```yaml
scenario_contract: ../../contracts/http-client.yaml
scenario_run: node client.js
```

The runner creates one scenario per indexed entry. A package can declare
`expected_violations` for an entry under its quoted ordinal. It can override its
`spans`, `metrics`, or `events` by field under `scenarios`, keyed by the
quoted zero-padded ordinal (for example `"0000"`). Unknown ordinals and other
override fields are rejected; the action and command remain shared.
Set a field to `null` to leave that signal unchecked instead of inheriting the
shared expectation.
Semantic-only span expectations may omit `count`, so they check every matching
span without requiring a particular number of spans.

Each entry runs under a fresh weaver report with
`OTEL_CONFORMANCE_SCENARIO_ACTION` set to the selected `action` as JSON and
`OTEL_CONFORMANCE_SCENARIO_INDEX` set to its zero-based list index. The command
reads the action directly, or uses the index when its language helper owns a
full-contract representation. Reports use stable zero-padded ordinal filenames,
while CLI and pytest output prefix `description` with its index; repeated
descriptions do not merge entries.

`--scenario` takes the zero-padded ordinal, not the displayed label. To run the
first entry above, pass `--scenario 0000` rather than `[0] Sends one request.`.

`env` configures the scenario process. The real process environment wins over
it, so exporting a real key and base URL points a scenario at a real provider
instead of a mock. What the runner injects — the OTLP endpoint, the server URL
— wins over both, since those name what this run actually started.

### Known violations

A package can keep a shared contract's `expect.attributes` checks and record
a known mismatch in `data.json` by declaring it under `expected_violations`.
For example, this package accepts a missing or incorrect PostgreSQL namespace
for the first query:

```yaml
scenarios:
  "0000":
    expected_violations:
      - id: contract_attribute_assertion_failed
        context:
          scenario: "0000"
          match: {attributes: {db.system.name: postgresql}}
          attribute_key: db.namespace
        reason: The instrumentation reports the database name without the schema.
```

For `contract_attribute_assertion_failed` and `contract_attribute_mismatch`,
`context.attribute_key` is enough: leaving out `scenario` or `match` accepts
the gap on every scenario or span selector. Declared at the top level, this
accepts the namespace gap in every scenario:

```yaml
expected_violations:
  - id: contract_attribute_assertion_failed
    context: {attribute_key: db.namespace}
    reason: The instrumentation reports the database name without the schema.
```

A `contract_attribute_assertion_failed` entry must set `attribute_key`.

Violations weaver reports are failures unless you declare them, with a reason:

```yaml
  tool_calling:
    expected_violations:
      - id: genai_expected_attribute_missing
        context:
          operation: execute_tool
          missing_attribute: gen_ai.tool.call.id
        reason: >-
          The SDK does not expose the tool call id — https://github.com/…/86
```

A declared violation weaver *stops* reporting fails too, so suppressions don't
outlive the gap that caused them.

`context` is matched in full — the same finding `id` with a different context
is a different finding. Leave it out to accept **every** finding with that
`id`, which is what you want when they're one gap seen many times:

```yaml
    expected_violations:
      - id: extends_namespace
        reason: Attributes this implementation adds under `gen_ai`.
```

That trades away some of the signal: a declaration covering a whole class
stops telling you when the class *shrinks*, only when it empties. Reach for it
when the members are interchangeable, and write them out when each is its own
gap. (`context: {}` is not the same thing — it declares a finding that carried
no context at all.)

Declare them at the top level instead, and every scenario gets them — the
right place for a gap that belongs to the instrumentation rather than to one
program:

```yaml
expected_violations:
  - id: genai_span_kind_unexpected
    context: {operation: chat, kind: internal}
    reason: Inference is a remote call, so semconv expects kind=client.
```

A scenario's own list is merged on top. The two levels differ in one way
besides scope: a top-level entry only ever *suppresses*, so a scenario that
doesn't reach that gap isn't failed for it, while a scenario's own is still
required to be reported. Declaring the same `id` at both levels is an error —
two reasons for one finding, and no way to tell which one is stale.

## Advice policies

Weaver checks what a run emits against the registry. On top of that it runs
advice policies — rego files that state what the registry can't. The runner
ships the ones that hold for every domain, in
[`policies/`](src/opentelemetry/conformance/policies): an instrumentation must
not set span status to `OK`, `error.type` must be set on a failed span and only
on a failed span, and a name the registry doesn't define shouldn't be in one of
its namespaces.

A domain adds its own; the two sets are loaded together, each as its own
`--advice-policies`. `weaver.policies` in a `conformance.yaml` takes one path or
a list, and `--policies` can be repeated. Every file lands in one rego package,
so prefix your helpers: weaver fails when two sources define the same one.

For new advice about a single attribute, put its name in
`context.attribute_key` so the dashboard can group repeated findings for that
attribute even when their messages differ.

## The coverage model

A complete run reduces to one committed `data.json`. The built-in reduction
keys it on the spans a scenario *declares*, which is all the runner can do on
its own. A wrapper replaces that with the registry's own view: what each
registry span type, metric and event declares, and which of those attributes
the run carried.

That view is `weaver registry generate --v2` over the
[coverage-model template](src/opentelemetry/conformance/weaver-templates/coverage-model).
A session reuses a cached model for its registry pin and template when
available, or resolves one before running scenarios. With `--registry`, editing,
deleting, or renaming YAML files that Weaver reads in the registry or its local
dependencies invalidates the cached model. Finish registry edits before starting
the session; if files change during resolution, the runner can return a model
without caching it.

Registries with URL or archive dependencies resolve on every call, as do
published registries and registries that depend on them. The runner disables
`follow_symlinks` and `include_unreferenced`, so changing those settings in a
`.weaver.toml` above the working directory doesn't affect the model. While that
file sets `[resolve.schema_url_overrides]`, every model, pinned or not, resolves
on every call.

`coverage-models/working-trees` and `coverage-models/pinned` each keep the 8 most
recently used models. On Windows, an open model that cannot be removed stays
until a later prune. Models stored directly in `coverage-models/` come from
older runners and can be deleted; they are not pruned. Set `SEMCONV_CACHE` to
a directory Weaver doesn't read as part of the registry or a local dependency,
such as a hidden `.cache` directory inside the registry.

To use the resolved model in your own reports, call `coverage_model_for(registry)`.
The returned path stays valid until the calling process exits, even if another run
prunes the cache. Copy the file if it needs to outlive that process. Cached
filenames include the pin or registry name and a fingerprint. List them with:

```console
python -c "from opentelemetry.conformance import cache_dir; print(*sorted((cache_dir() / 'coverage-models').glob('*/*.json')), sep='\n')"
```

An attribute counts as covered when any sample of that signal carried it,
whatever its requirement level. A required attribute the implementation
sometimes omits is a semconv violation, which weaver reports and the run fails
on; the signal sections say what an implementation emits, and the `findings`
section beside them says what was wrong with it.

## Wrapping it for your repo

Your repo's conventions — the canonical registry and policies, what a run
should produce — belong in one place, so each directory's YAML stays small.

The lasting way is a wrapper package. It registers a `SessionFactory` under
the `opentelemetry_conformance_runners` entry-point group:

```toml
[project.entry-points.opentelemetry_conformance_runners]
genai-conformance = "genai_conformance:genai_session"
```

and a directory asks for it by that name:

```yaml
runner: genai-conformance
runner_config:
  provider: example
```

`otel-conformance <dir>` and `pytest <dir>` both resolve it, so several
conventions domains coexist in one checkout — each directory gets its own
registry and reduction. A factory is `conformance_session` with defaults
applied; [`genai_conformance/__init__.py`](../gen-ai/runner/src/genai_conformance/__init__.py)
is a whole one. A directory naming no runner runs against whatever the command
line passes. The optional `runner_config` mapping reaches the selected factory
as `PackageSpec.runner_config`; the factory validates its own keys and values.

Everything a wrapper supplies can also be passed on the command line, which is
how you try one out before writing it:

```sh
otel-conformance path/to/directory \
    --registry …/model --policies …/policies \
    --env MOCK_LLM_URL='${MOCK_SERVER_URL}' \
    --server 'env PYTHONPATH=…/src python -m my_mocks.server --port ${PORT}' \
    --data-command ./reduce-coverage
```

`--server` is told its port through `${PORT}` and its base URL reaches the
scenarios as `MOCK_SERVER_URL`. To use another name, map it from
`${MOCK_SERVER_URL}` in `env`, as with `MOCK_LLM_URL` above. Prefer declaring
the server in `conformance.yaml`: a scenario that talks to a mock should say
which one.

`semconv_coverage(classify, model)` builds the reduction most wrappers want —
per registry span type, metric and event, which of its declared attributes the
run carried. It needs one thing the registry can't answer, which is how to
recognise a span of each type; the rest, including resolving the registry into
a coverage model, the runner does.

A domain's `config` is a `.weaver.toml` appended to the runner's
[defaults](src/opentelemetry/conformance/weaver-defaults.toml), which is where
findings a domain doesn't own are filtered out — an attribute the domain's
registry doesn't declare, but that the instrumentation is right to set, is not
a finding about it. Filter only those: something an implementation should fix
stays reported. `--weaver-config` replaces both.

`--data-command` replaces the built-in coverage reduction with a shell command
run after a complete (unfiltered) run: `"$1"` is the report directory, `"$2"`
the instrumented library, `"$3"` the instrumentation library, and the JSON it
prints becomes the data file. A non-zero exit or output that isn't JSON fails
the run.

```sh
--data-command 'jq -s --arg impl "$3" "{(\$impl): [.[].samples[].span.name]}" "$1"/*.json'
```

A directory overrides any of it by declaring `weaver:` or `server:` itself,
field by field — `server: {health: /ready}` keeps your server and only changes
where it is probed. Paths declared inside a `conformance.yaml` are relative to
that file, paths on the command line to your shell.

`registry` also takes a git URL in weaver's own syntax, with an optional ref
and sub folder:

```yaml
weaver:
  registry: https://github.com/open-telemetry/semantic-conventions-genai.git@67dff024[model]
```

It is downloaded into `$SEMCONV_CACHE` under its ref and reused, so a ref that
moves is fetched once until the cache is cleared. Only `github.com` URLs, since
what is fetched is a GitHub archive.

## Limitations

- **Only exercised against Python scenarios** so far. That is a convention of
  use rather than of design: a scenario gets everything it needs — OTLP
  endpoint and protocol, metric export interval, server URL — as environment
  variables and names its own `run` command, so another language only needs
  its own adapter.
- **Weaver live-check is the only backend**, so what it can't observe can't be
  checked. Expectations select spans only, by attribute value or kind — not by
  name, status or parent — and add count and attribute assertions on top of
  weaver's own conformance checks. Metrics and events are matched by name.
  Content isn't checked: whether a tool call round-tripped through the
  messages belongs in unit tests.
- **Servers are started, not managed.** A declared `server` must listen on
  `${PORT}` and answer a health endpoint. Anything with a different lifecycle
  — a container pool, a shared staging backend — you run yourself and pass the
  URL in with `--env`.
- **Scenarios run one at a time**, each under its own live-check.
