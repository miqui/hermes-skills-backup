# Keyless CI for repos with LLM-touching Python scripts

Validated 2026-09-08 building `miqui/AI-evals` (Braintrust LLM-as-judge topic,
Python 3.12). Pattern: the repo's eval/example scripts call real model APIs,
but CI has no credentials by design — the user runs LLM-backed scripts
locally with keys exported as env vars (e.g. `ANTHROPIC_API_KEY`,
`BRAINTRUST_API_KEY`). CI covers lint + deterministic smoke tests only.

## Why clients fail at import, not at call time

The OpenAI Python SDK raises `OpenAIError: Missing credentials` the moment the
client object is *constructed* with the key env var unset or empty —
module-level `client = OpenAI()` in an eval script fails at import, long before
any network call. Any smoke test that imports the scripts under test therefore
fails in a keyless CI environment even though the scripts themselves are
correct.

The Anthropic Python SDK differs: `client = Anthropic()` constructs without a
key and only the first request fails. (Checked with openai 3.76.1 and
anthropic 2.25.0; test the versions you use.)

## The pattern

1. **Tests, not CI, own the dummy credentials.** In the pytest file, an
   autouse fixture sets dummy values via `monkeypatch.setenv` (e.g.
   `OPENAI_API_KEY: test-dummy-key-not-real`). Import the script *inside* the
   test (`importlib.import_module("my_eval")`): fixtures run after pytest has
   collected the test file, so a top-of-file import still raises. Construction
   then succeeds, and no request is made at import time because the scripts
   only call the client inside `task()` / `__main__` blocks.
2. **The workflow pins keys to empty strings.** In the test job's `env:`, set
   every provider key to `""` (e.g. `ANTHROPIC_API_KEY: ""`). This documents
   the intent and overrides a key set in a wider `env:` block. It does not
   block network access: a test that reads a key from anywhere else can still
   reach a provider.
3. **Smoke tests stay deterministic.** Test only what runs without a model:
   module imports succeed, pure code scorers (exact match), constant tables
   (choice-score maps). Never assert on LLM output in CI.
4. **Match the CI Python version locally.** The host may lack the CI version
   (e.g. only 3.14/3.11/3.9 installed while CI targets 3.12). Provision the
   exact version with `uv venv --python 3.12 .venv` so local verification
   equals CI verification before publishing.
5. **Version-floor deps against PyPI reality, not docs.** Braintrust docs
   examples suggested `autoevals>=0.16.0`, but PyPI's latest then was 0.3.0
   (0.6.2 in December 2026).
   A docs-transcribed version floor makes `uv pip install -e .` unresolvable.
   Resolve real versions with uv/pip before committing the floor.

## Resolved workflow shape (AI-evals ci.yml)

- Triggers: `pull_request` (Miguel's standing rule: validation on every PR) +
  `workflow_dispatch`; `concurrency` group canceling in-progress runs.
- Two jobs: `lint` (ruff check + ruff format --check) and `smoke` (pytest,
  empty-string provider keys). Both: `actions/setup-python` with
  `cache: pip`, `pip install -e '.[dev]'`.

## Known deviation to fix on next PR

The published `ci.yml` uses outdated tag refs (`actions/checkout@v4`,
`actions/setup-python@v5`) and has no `permissions:` block, both against
section 3 of this skill (still so on 2026-12-27). Fix them in one `ci:` PR
before adding more jobs. Releases current on that date — re-resolve before use:

```yaml
permissions:
  contents: read

# in each job's steps:
- uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
  with:
    persist-credentials: false
- uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # v7.1.0
```
