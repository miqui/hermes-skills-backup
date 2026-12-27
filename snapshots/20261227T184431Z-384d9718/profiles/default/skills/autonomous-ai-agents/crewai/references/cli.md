# CrewAI CLI, install, and project layouts

Verified against crewai 1.15.54 (2026-12-25) by reading the `crewai-cli` 1.15.54 wheel source and templates, plus the docs. **No CLI command was executed.** Run `crewai <command> --help` before relying on a flag.

Sources: https://docs.crewai.com/en/concepts/cli, https://docs.crewai.com/en/installation, https://docs.crewai.com/en/guides/migration/upgrading-crewai, https://docs.crewai.com/en/changelog, https://pypi.org/project/crewai/

## Install and upgrade

- Requires Python `>=3.10,<3.14`.
- `crewai` pulls the separate `crewai-cli` and `crewai-core` packages.
- `uv tool install crewai`, then `uv tool update-shell` only if uv warns about `PATH`.
- `crewai --version` or `crewai version [--tools]`.
- `uv tool install crewai --upgrade` upgrades the global CLI only.
- Generated projects depend on `crewai[tools]>=<cli version>,<2.0.0`.
- `crewai install` wraps `uv sync` (JSON crews: `--no-install-project`) and forwards extra args to it, for example `--upgrade-package crewai --upgrade-package crewai-tools`.
- `crewai update` converts a Poetry project to uv. It does not upgrade CrewAI.
- CrewAI's own packages set `exclude-newer = "3 days"` (per the installation docs); pin explicitly if a very new transitive fix is needed.
- Extras include: `anthropic`, `aws`, `bedrock`, `azure-ai-inference`, `google-genai`, `litellm`, `a2a`, `chromadb`, `mem0`, `qdrant`, `file-processing`, `tools`.

## Create

`crewai create crew|flow|agent|tool|skill|template <name>`

| Command | Result |
|---|---|
| `create crew <name>` | JSON-first crew (default) |
| `create crew <name> --classic` | Python/YAML crew |
| `create flow <name>` | Python Flow |
| `create flow <name> --declarative` | YAML Flow (`flow.yaml`, `schema: crewai.flow/v1`) |
| `create agent <name> [--format json\|yaml\|python]` | standalone agent project (default `agent.json`) |
| `create skill <name> [--no-project]`, `create tool <name>`, `create template <name>` | resource scaffolds |

Crew options include `--provider` and `--skip-provider`.

**Auto-run hazard:** in a terminal, creating a crew or flow asks `Run it now? [Y/n]`. Enter starts `crewai run`, which installs dependencies and calls the model. Answer `n`. It does not ask with `CREWAI_DMN=true` or when stdin/stdout is not a terminal. With `CREWAI_DMN=true`, TYPE and NAME are required, crews skip provider setup, and no keys are asked for or written; pass `--provider` if the default model is not wanted.

Deprecated aliases that print a warning: `crewai tool create`, `crewai skill create`, `crewai template add`; underscore flags such as `--skip_provider`.

## Layouts (from templates/docs)

JSON crew (default, no `src/`):

```text
<project>/
  .gitignore  .env  README.md
  crew.jsonc
  agents/<agent_name>.jsonc
  tools/  skills/  knowledge/
  pyproject.toml          # [tool.crewai] type = "crew", definition = "crew.jsonc"
```

`.env` is written by the key setup and may be absent with `--skip-provider` or `CREWAI_DMN=true` (UNVERIFIED). Never print it.

- **Classic crew:** `config/agents.yaml`, `config/tasks.yaml`, `crew.py`, `main.py`, `tools/`, `knowledge/`, `skills/` under `src/<package>/`.
- **Python Flow:** `src/<package>/main.py` with `crews/content_crew/{config/, content_crew.py}`; `[tool.crewai] type = "flow"`.
- **Declarative Flow:** `flow.yaml`, `AGENTS.md`, `README.md`, `pyproject.toml`.

Read `[tool.crewai]` in `pyproject.toml` first; older projects use other layouts.

Crew JSONC keys: `name`, `agents`, `tasks[]` (`name`, `description`, `expected_output`, `agent`, `context`, `output_file`, `markdown`, `guardrail`/`guardrails`), `process`, `verbose`, `memory`, `planning`, `planning_llm`, `manager_llm`, `chat_llm`, `inputs`. Comments and trailing commas are allowed. If both `agents/<name>.jsonc` and `.json` exist, the JSONC file is used.

## Command cheat sheet

| Command | Notes |
|---|---|
| `crewai run [--inputs '{"topic":"x"}']` | crew, flow, or standalone agent; **billable** |
| `crewai install [uv sync args]` | sync the lockfile |
| `crewai test [-n 3] [-m MODEL]` | LLM-scored evaluation; billable; help text says OpenAI models only |
| `crewai train [-n 5] [-f trained_agents_data.json]` | interactive and billable; `.pkl` files are rejected since 1.15.53 |
| `crewai log-tasks-outputs` | task IDs from the latest kickoff |
| `crewai replay -t <task_id>` | replay from that task onward |
| `crewai reset-memories -m\|-kn\|-akn\|-k\|-a` | **destructive**; code deprecates `-l/-s/-e` in favor of `-m` (docs still list the old flags) |
| `crewai memory` | memory TUI |
| `crewai chat` | needs `chat_llm` |
| `crewai flow plot` | plot the project flow |
| `crewai flow states\|state\|diff <flow_uuid>` | inspect persisted flow state |
| `crewai flow add-crew <name>` | add a crew to a flow project |
| `crewai flow kickoff` | deprecated; use `crewai run` |
| `crewai checkpoint [list\|info <path>\|resume [<id>]]` | checkpoint TUI and tools |
| `crewai traces enable\|disable\|status` | tracing preference; enabling uploads run data |

**Platform and account commands** (`login`, `logout`, `deploy ...`, `eval`, `org`, `enterprise`, `triggers`, tool/skill publish): use only when the user asks. They contact CrewAI AMP. `deploy` can upload env vars such as API keys, and `deploy` or `eval --models` without a login can create a temporary CrewAI account.

Tracing precedence (docs): `tracing=` on the object, then `CREWAI_TRACING_ENABLED`, then the `crewai traces` preference.

## Release changes that affect projects

| Version | Change |
|---|---|
| 1.15.54 | fixed import of `crewai` and `crewai-tools` on a default install |
| 1.15.53 | `instructor` moved into the `litellm` extra; training artifacts are JSON, not pickle |
| 1.15.42 | ChromaDB became an optional extra; Knowledge defaults to local Qdrant |
| 1.15.29 | **breaking:** `CrewAgentExecutor` removed; agent runtime behavior changed (see SKILL.md) |
| 1.15.12 | scaffolding unified under `crewai create <resource>` |
| 1.15.0 | `crewai flow kickoff` consolidated into `crewai run`; JSON-first crew quickstart |
| 1.14.5 | CLI split into `crewai-cli`; `function_calling_llm` deprecated |
| 1.14.0 | `CodeInterpreterTool` removed; code execution parameters deprecated |

Upgrading note: memory stores built with 1536-dimension embeddings may not match the current OpenAI default (`text-embedding-3-large`, 3072). Configure the old embedder, or reset memory only with the user's approval.
