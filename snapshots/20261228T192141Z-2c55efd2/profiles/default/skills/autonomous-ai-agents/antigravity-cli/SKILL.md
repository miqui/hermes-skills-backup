---
name: antigravity-cli
description: "Operate the Antigravity CLI (agy): plugins, auth, sandbox."
version: 0.3.0
author: Tony Simons (asimons81), Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [Coding-Agent, Antigravity, CLI, Auth, Plugins, Sandbox]
    related_skills: [codex, claude-code, opencode, hermes-agent]
---

# Antigravity CLI (`agy`)

Operator guide for the Antigravity CLI, invoked as `agy`. Run all `agy`
commands through the Hermes `terminal` tool; inspect its config and logs with
`read_file`. This skill is reference + procedure — it does not wrap a network
API, so there is nothing to authenticate from Hermes itself.

## When to Use

- Installing, updating, or smoke-testing the `agy` binary
- Driving non-interactive `agy --print` / `agy -p` one-shots
- Debugging Antigravity auth, sandbox, permissions, or plugin state
- Reading Antigravity settings, keybindings, conversations, or logs

## Mental model

Antigravity has two layers — keep them distinct or the guidance will be wrong:

1. **Shell wrapper commands** — `agy help`, `agy install`, `agy plugin`,
   `agy update`, `agy models`, `agy login`, `agy mcp`. Run these through the `terminal` tool.
2. **Interactive in-session slash commands** — `/config`, `/permissions`,
   `/skills`, `/agents`, etc. These only exist inside a running `agy` TUI
   session, not on the shell wrapper.

`agy help` shows the shell wrapper surface, NOT the in-session slash commands.

## Prerequisites

- The `agy` binary on PATH. Verify through the `terminal` tool:
  `command -v agy && agy --version`.
- No env vars or API keys required by this skill — Antigravity manages its own
  auth via the OS keyring / browser sign-in (see Authentication below).
  `agy login --status` exits 0 when signed in. Print mode fails with an
  authentication error when no login is cached.

## How to Run

Invoke every `agy` command through the `terminal` tool. Examples:

```
terminal(command="agy --version")
terminal(command="agy help")
terminal(command="agy plugin list")
terminal(command="agy --print 'Summarize the repo in 3 bullets'", workdir="/path/to/project")
```

For an interactive multi-turn TUI session, launch `agy` with `pty=true` (and
tmux for capture/monitoring), the same pattern the `codex` / `claude-code`
skills use. For one-shot smoke tests and scripted prompts, prefer
`agy --print` (non-interactive).

To inspect Antigravity's own files, use `read_file` on the paths under Core
paths below — do not `cat` them through the terminal.

## Delegation patterns

`agy` is a coding-agent backend in the same family as `codex` / `claude-code`,
so the same delegation shapes apply. Use these when handing real work (features,
fixes, reviews, second opinions) to Antigravity rather than just smoke-testing.

### One-shot (preferred for scripted prompts and second opinions)

```
terminal(command="git diff main...HEAD > review.diff && agy -p 'Review the changes in review.diff for bugs and security issues' --mode plan --output-format json --print-timeout 5m", workdir="/path/to/repo", timeout=330)
```

`-p` is non-interactive: it runs the prompt and exits. Pick the engine with
`--model <slug>` and `--effort low|medium|high|xhigh|max`; run `agy models` for
the models your account has, because the list changes often. Add extra context
roots with repeatable `--add-dir`.

### Permissions in print mode

Nobody can answer a prompt in print mode, so policy decides:

| Setting | What runs without asking |
|---------|--------------------------|
| `--mode auto` | Workspace edits, sandboxed commands and commands judged safe. This is the **starting mode** on personal accounts where the OS sandbox works |
| `--mode accept-edits` | Workspace edits; commands still follow the permission rules |
| `--mode plan` | Asks the agent to research and outline before it edits |
| `permissions.allow` rules | Only the tools you list, e.g. `command(git)`, `command(regex:npm run (build|lint|test))` |
| `--dangerously-skip-permissions` | **Everything**: file writes, commands, web and MCP calls |

Pass `--mode` explicitly, so a run does not change with the account or machine.
Rules apply in the order deny, ask, allow.

### Long / bounded runs (tests, builds, multi-file changes)

Background it and get notified on completion, the same as the `codex` skill:

```
terminal(command="agy -p 'Implement the change described in TASK.md and run the tests' --mode auto --print-timeout 30m", workdir="/path/to/repo", background=true, notify_on_complete=true)
# then: process(action="poll"/"log"/"wait", session_id=<id>)
```

If a command the task needs is refused, add a narrow `permissions.allow` rule
for it in `settings.json`.

**`--dangerously-skip-permissions` turns off every approval for the run.** A
wrong or injected instruction can then write any file, run any command and use
the network as your user. Use it only when the user asks for it, and only with
the whole `agy` process in a container or VM. A git worktree is not isolation.

### Interactive multi-turn (PTY + tmux)

For a conversational session, launch `agy -i` (or bare `agy`) under `pty=true`
with tmux for `capture-pane` / `send-keys`, exactly the pattern documented in
the `codex` / `claude-code` skills. Resume later with `--continue` / `-c` or a
specific `--conversation <id>`.

### Parallel instances (batch sub-issue / worktree fan-out)

Create one git worktree per task and launch an independent `agy -p` in each
(background), then collect results — same worktree fan-out the `codex` skill
uses for batch issue fixing. Bound concurrency to what the machine and your
review capacity can absorb.

### Output and time limits

- `--output-format` is `text` (default), `json` or `stream-json`. The JSON
  object has `status` (`SUCCESS`, `ERROR`, `CANCELED`, ...), `response`,
  `conversation_id`, `num_turns`, `usage`, and `error` on failure. There is no
  cost field. Diagnostics go to stderr.
- `--json-schema '<schema>'` (or a `.json` file path) puts the parsed answer in
  `structured_output`.
- A failed run exits non-zero. Check the exit code and `status`.
- There is no `--max-turns`, and a print run has **no time limit by default**.
  Set `--print-timeout 20m`, and a slightly longer `terminal` `timeout=` so the
  outer call doesn't cut the run short.

### Orchestration boundary

Antigravity is a **worker execution backend or third-opinion reviewer** — an
execution detail owned by the agent/profile running a task, NOT a first-class
orchestration primitive. Do not put `agy` on a kanban board as its own card or
treat it as a coordination layer; route work through the normal task graph and
let the assigned worker choose `agy` (vs. codex/claude-code/direct tools) as its
method. Reach for it explicitly only when the user asks, when a worker is
configured to wrap it, or when you want a Gemini-family cross-check against
another agent's plan or diff.

## Core paths

- Binary / entrypoint: `agy`
- App data dir: `~/.gemini/antigravity-cli/`
- Settings file: `~/.gemini/antigravity-cli/settings.json`
- Keybindings file: `~/.gemini/antigravity-cli/keybindings.json`
- Logs: `~/.gemini/antigravity-cli/log/cli-*.log`
- Conversations: `~/.gemini/antigravity-cli/conversations/`
- Brain artifacts: `~/.gemini/antigravity-cli/brain/`
- History: `~/.gemini/antigravity-cli/history.jsonl`
- Plugin staging: `~/.gemini/antigravity-cli/plugins/<plugin_name>/`

## Quick Reference

### Wrapper commands
- `agy login` / `agy logout`, `agy login --status`
- `agy models`, `agy agents`, `agy usage`
- `agy mcp`, `agy plugin` / `agy plugins`
- `agy conversations` (list, clean, compact)
- `agy changelog`, `agy help`, `agy install`, `agy update`

### Useful flags
- `--add-dir`
- `--continue` / `-c`
- `--conversation`
- `--mode accept-edits|auto|plan`
- `--model`, `--effort`, `--agent`
- `--print` / `-p` / `--prompt`
- `--print-timeout`
- `--output-format`, `--input-format`, `--json-schema`
- `--settings` (JSON or file; this session only)
- `--dangerously-skip-permissions` (turns off all approvals; see above)
- `--prompt-interactive` / `-i`
- `--sandbox`
- `--log-file`
- `--version`

### Plugin subcommands (`agy plugin --help`)
- `list`, `import [source]`, `install <target>`, `uninstall <name>`,
  `enable <name>`, `disable <name>`, `validate [path]`, `link <mp> <target>`,
  `help`

### Install flags (`agy install --help`)
- `--dir`, `--skip-aliases`, `--skip-path`

### In-session slash commands
- **Conversation control:** `/resume` (`/switch`), `/rewind` (`/undo`),
  `/rename <name>`, `/clear` (`/new`), `/fork` (`/branch`), `/compact`, `/exit`
- **Settings & tools:** `/config` (`/settings`), `/permissions`, `/model`,
  `/effort`, `/keybindings`, `/statusline`, `/tasks`, `/skills`, `/mcp`,
  `/plugin`, `/open <path>`, `/diff`, `/usage`, `/logout`, `/agents`
- **Prompt helpers:** `@` path autocomplete, `!` runs a terminal command
  directly, `?` opens the shortcuts list, `Shift+Tab` cycles execution modes

## Settings and permissions

### Common settings keys (`settings.json`)
- `agentMode`: `""` (default mode), `accept-edits`, `auto`, `plan`
- `toolPermission` (see below)
- `allowNonWorkspaceAccess` (default `false`)
- `permissions.allow` / `ask` / `deny`
- `trustedWorkspaces` (managed by the CLI)
- `model`, `colorScheme`

### Tool permission presets (`toolPermission`)
- `request-review` (default): asks before write, shell, web and MCP tools
- `proceed-in-sandbox`: runs sandboxed commands without asking
- `strict`: overrides auto mode
- `always-proceed`: never asks; the same as `--dangerously-skip-permissions`,
  so don't save it as a default outside a container or VM

### Sandbox behavior
- `enableTerminalSandbox` is a boolean in `settings.json`; default `false`.
  Auto mode uses the sandbox either way.
- The sandbox limits shell commands to the workspace and temp directories with
  no network. If the machine has no working sandbox, `--sandbox` has no effect.
- Launch-time overrides (`--sandbox`, `--dangerously-skip-permissions`) can
  supersede persistent settings for the current session.

## Authentication behavior

- The CLI tries the OS secure keyring first.
- With no saved session, it falls back to browser-based Google sign-in.
- Locally it opens the default browser; over SSH it prints an authorization URL
  and expects the auth code pasted back.
- `/logout` removes saved credentials.

## Plugins

- Plugins stage under `~/.gemini/antigravity-cli/plugins/<plugin_name>/`.
- They can bundle skills, agents, rules, MCP servers, and hooks.
- `agy plugin list` returning no imported plugins is a valid empty state.

## Pitfalls

- `agy help` shows wrapper commands, not interactive slash commands.
- `agy --version` is the safe non-interactive version check; `agy version` is
  interactive and can fail without a real TTY.
- First place to look for failures: `~/.gemini/antigravity-cli/log/cli-*.log`
  (read with `read_file`).
- Don't confuse persistent JSON settings with launch-time overrides.
- `~/.gemini/antigravity-cli/bin/agentapi` is a thin wrapper to `agy agentapi`.
- On WSL, token storage is file-based, so auth issues are usually local-file /
  session-state problems, not browser-only problems.
- Workspace identity can depend on launch directory and the `.antigravitycli`
  project marker.
- The JSON fields differ from Claude Code: `response` and `conversation_id`, not
  `result` and `session_id`.
- Bound print runs with `--print-timeout` (default: no limit), not `--max-turns`
  (which does not exist on `agy`). The mode flag is `--mode`, not
  `--permission-mode`.

## Verification

Confirm the install is real and usable, all through the `terminal` tool (read
files with `read_file`):

1. `terminal(command="command -v agy")`
2. `terminal(command="agy --version")`
3. `terminal(command="agy help")`
4. `terminal(command="agy plugin list")`
5. `read_file` on `~/.gemini/antigravity-cli/settings.json`
6. `read_file` on the latest `~/.gemini/antigravity-cli/log/cli-*.log`
7. If needed, `read_file` on `~/.gemini/antigravity-cli/keybindings.json`

## Support files

- `references/cli-docs.md` — condensed notes from the official CLI docs.
