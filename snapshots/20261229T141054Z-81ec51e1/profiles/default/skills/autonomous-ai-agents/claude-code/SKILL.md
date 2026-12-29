---
name: claude-code
description: "Delegate coding to Claude Code CLI (features, PRs)."
version: 2.3.0
author: Hermes Agent + Teknium
license: MIT
metadata:
  hermes:
    tags: [Coding-Agent, Claude, Anthropic, Code-Review, Refactoring, PTY, Automation]
    related_skills: [codex, hermes-agent, opencode]
---

# Claude Code — Hermes Orchestration Guide

Delegate coding tasks to [Claude Code](https://code.claude.com/docs/en/cli-reference) (Anthropic's autonomous coding agent CLI) via the Hermes terminal. Claude Code v2.x can read files, write code, run shell commands, spawn subagents, and manage git workflows autonomously.

## Prerequisites

- **Install:** see the [setup page](https://code.claude.com/docs/en/setup) for the native installer (recommended), or use `brew install --cask claude-code` or `npm install -g @anthropic-ai/claude-code`
- **Auth:** run `claude` once to log in (browser OAuth for Pro/Max, or set `ANTHROPIC_API_KEY`)
- **Console auth:** `claude auth login --console` for API key billing
- **SSO auth:** `claude auth login --sso` for Enterprise
- **Check status:** `claude auth status` (JSON) or `claude auth status --text` (human-readable)
- **Health check:** `claude doctor` — checks auto-updater and installation health
- **Version check:** `claude --version` (requires v2.x+)
- **Update:** `claude update` or `claude upgrade`

## Two Orchestration Modes

Hermes interacts with Claude Code in two fundamentally different ways. Choose based on the task.

### Mode 1: Print Mode (`-p`) — Non-Interactive (PREFERRED for most tasks)

Print mode runs a one-shot task, returns the result, and exits. No PTY needed. No interactive prompts. This is the cleanest integration path.

```
terminal(command="claude -p 'Add error handling to all API calls in src/' --allowedTools 'Read,Edit' --max-turns 10", workdir="/path/to/project", timeout=120)
```

**When to use print mode:**
- One-shot coding tasks (fix a bug, add a feature, refactor)
- CI/CD automation and scripting
- Structured data extraction with `--json-schema`
- Piped input processing (`cat file | claude -p "analyze this"`)
- Any task where you don't need multi-turn conversation

### Subscription-backed worker calls on an API-key host

If the intended route is an authenticated Claude Code subscription but the host also exports `ANTHROPIC_API_KEY` or `ANTHROPIC_AUTH_TOKEN`, unset those variables for the `claude` subprocess. With `-p`, Claude Code always uses an exported API key instead of its stored OAuth login. (`ANTHROPIC_TOKEN` is a Hermes variable; unset it too, so the worker gets no credential it doesn't need.)

```bash
env -u ANTHROPIC_API_KEY -u ANTHROPIC_AUTH_TOKEN -u ANTHROPIC_TOKEN \
  claude -p 'Review the selected files and return findings only.' \
  --allowedTools 'Read' --max-turns 5
```

Verify the desired OAuth login beforehand with `claude auth status --text`. Do **not** use `--bare` for subscription-backed calls: bare mode bypasses OAuth and requires an API key. Keep API-key and subscription-backed workers explicit and separate.

### What print mode does without asking

Print mode shows no dialogs. That has two effects:

- **Permissions:** a tool call that would need approval is denied, not approved. Pre-approve what the task needs with `--allowedTools`, or set `--permission-mode acceptEdits`, `auto` or `dontAsk`. For unattended runs add `--permission-prompts none`.
- **Trust:** there is no workspace trust prompt, so the hooks in the repository's `.claude/settings.json` and the servers in its `.mcp.json` run, even in a folder you never trusted. In a repository you didn't write, pass `--setting-sources user` so neither is loaded.

### Mode 2: Interactive PTY via tmux — Multi-Turn Sessions

Interactive mode gives you a full conversational REPL where you can send follow-up prompts, use slash commands, and watch Claude work in real time. **Requires tmux orchestration.**

```
# Start a tmux session
terminal(command="tmux new-session -d -s claude-work -x 140 -y 40")

# Launch Claude Code inside it
terminal(command="tmux send-keys -t claude-work 'cd /path/to/project && claude' Enter")

# Wait for startup, then send your task
# (after ~3-5 seconds for the welcome screen)
terminal(command="sleep 5 && tmux send-keys -t claude-work 'Refactor the auth module to use JWT tokens' Enter")

# Monitor progress by capturing the pane
terminal(command="sleep 15 && tmux capture-pane -t claude-work -p -S -50")

# Send follow-up tasks
terminal(command="tmux send-keys -t claude-work 'Now add unit tests for the new JWT code' Enter")

# Exit when done
terminal(command="tmux send-keys -t claude-work '/exit' Enter")
```

**When to use interactive mode:**
- Multi-turn iterative work (refactor → review → fix → test cycle)
- Tasks requiring human-in-the-loop decisions
- Exploratory coding sessions
- When you need to use Claude's slash commands (`/compact`, `/review`, `/model`)

## PTY Dialog Handling (CRITICAL for Interactive Mode)

Claude Code presents up to two confirmation dialogs on first launch. You MUST handle these via tmux send-keys:

### Dialog 1: Workspace Trust (first visit to a directory)
```
❯ 1. Yes, I trust this folder    ← DEFAULT (just press Enter)
  2. No, exit
```
**Handling:** `tmux send-keys -t <session> Enter`, only for a repository the user trusts. Accepting lets the repository's hooks and settings run commands on this machine.

### Dialog 2: Individual Permission Prompts (normal flow)

Each tool use that needs approval (file write, shell command, network) shows a prompt. Answer that one prompt:
```
# Read the prompt before answering it
terminal(command="tmux capture-pane -t <session> -p -S -30")
# Allow this one action (Enter = default "Yes"); Esc declines it
terminal(command="tmux send-keys -t <session> Enter")
```
Never send a blind `Enter` on a timer to approve prompts you have not read. That has the same effect as turning the prompts off.

For fewer prompts, use a narrower option than the full bypass:

| Option | What still stops |
|--------|------------------|
| `--allowedTools 'Edit,Bash(npm test *)'` | Everything you didn't list still prompts |
| `--permission-mode acceptEdits` | File edits in the working directory are accepted; most shell and network calls still prompt |
| `--permission-mode auto` | A classifier reviews actions in the background and blocks risky ones |

### Robust Dialog Handling Pattern
```
# Default launch: keep permission prompts enabled
terminal(command="tmux send-keys -t claude-work 'claude \"your task\"' Enter")

# Look first; send Enter only if the trust dialog is showing
terminal(command="sleep 4 && tmux capture-pane -t claude-work -p")
terminal(command="tmux send-keys -t claude-work Enter")

# Now wait for Claude to work
terminal(command="sleep 15 && tmux capture-pane -t claude-work -p -S -60")
```

**Note:** Claude Code remembers trust per repository, so the trust dialog does not appear again there. The exception is your home directory, where trust lasts for one session.

### Opt-in: --dangerously-skip-permissions (isolated environments only)

This turns off the permission prompts and most safety checks for the whole run: Claude can write any file, run any command and use the network without asking, and a prompt injection in a file or web page it reads runs unchecked. Deny rules and explicit ask rules still apply. `--permission-mode bypassPermissions` is the same thing.

Use it only when the user asked for it, and only with the whole Claude Code process inside a container, a VM, or the [sandbox runtime](https://code.claude.com/docs/en/sandbox-environments#sandbox-runtime), as a non-root user (Claude Code refuses the flag as root on Linux and macOS). A git worktree (including `claude -w`) separates file edits only; it does not limit filesystem, network or credential access. The built-in Bash sandbox (`/sandbox`) is not enough on its own either, because file tools, MCP servers and hooks still run on the host. Whatever is mounted in the container, including the login in `~/.claude`, stays reachable.

The first interactive use shows a warning:
```
❯ 1. No, exit                    ← DEFAULT (safe choice)
  2. Yes, I accept
```
To accept: `tmux send-keys -t <session> Down && sleep 0.3 && tmux send-keys -t <session> Enter`. Claude Code then saves `skipDangerousModePermissionPrompt: true` in `~/.claude/settings.json` and does not ask again; take that key out to bring the warning back.

## CLI Subcommands

| Subcommand | Purpose |
|------------|---------|
| `claude` | Start interactive REPL |
| `claude "query"` | Start REPL with initial prompt |
| `claude -p "query"` | Print mode (non-interactive, exits when done) |
| `cat file \| claude -p "query"` | Pipe content as stdin context |
| `claude -c` | Continue the most recent conversation in this directory |
| `claude -r "id"` | Resume a specific session by ID or name |
| `claude auth login` | Sign in (add `--console` for API billing, `--sso` for Enterprise) |
| `claude auth status` | Check login status (returns JSON; `--text` for human-readable) |
| `claude mcp add <name> -- <cmd>` | Add an MCP server |
| `claude mcp list` | List configured MCP servers |
| `claude mcp remove <name>` | Remove an MCP server |
| `claude agents` | Open agent view to monitor and dispatch background sessions (`--json` lists them) |
| `claude doctor` | Run health checks on installation and auto-updater |
| `claude update` / `claude upgrade` | Update Claude Code to latest version |
| `claude remote-control` | Start server to control Claude from claude.ai or mobile app |
| `claude install [target]` | Install native build (stable, latest, or specific version) |
| `claude setup-token` | Set up long-lived auth token (requires subscription) |
| `claude plugin` / `claude plugins` | Manage Claude Code plugins |
| `claude auto-mode` | Inspect or reset the auto mode classifier configuration |
| `claude ultrareview [target]` | Cloud multi-agent review of the current branch or a PR number |

## Print Mode Deep Dive

### Structured JSON Output
```
terminal(command="claude -p 'Analyze auth.py for security issues' --output-format json --max-turns 5", workdir="/project", timeout=120)
```

Returns a JSON object with:
```json
{
  "type": "result",
  "subtype": "success",
  "result": "The analysis text...",
  "session_id": "75e2167f-...",
  "num_turns": 3,
  "total_cost_usd": 0.0787,
  "duration_ms": 10276,
  "stop_reason": "end_turn",
  "terminal_reason": "completed",
  "usage": { "input_tokens": 5, "output_tokens": 603, ... },
  "modelUsage": { "claude-sonnet-5-6": { "costUSD": 0.0787, "contextWindow": 1000000 } }
}
```

**Key fields:** `session_id` for resumption, `num_turns` for agentic loop count, `total_cost_usd` for spend tracking, `subtype` for success/error detection (`success`, `error_max_turns`, `error_max_budget_usd`, `error_during_execution`, `error_max_structured_output_retries`).

### Streaming JSON Output
For real-time token streaming, use `stream-json` with `--verbose`:
```
terminal(command="claude -p 'Write a summary' --output-format stream-json --verbose --include-partial-messages", timeout=60)
```

Returns newline-delimited JSON events. Filter with jq for live text:
```
claude -p "Explain X" --output-format stream-json --verbose --include-partial-messages | \
  jq -rj 'select(.type == "stream_event" and .event.delta.type? == "text_delta") | .event.delta.text'
```

Stream events include `system/api_retry` with `attempt`, `max_retries`, and `error` fields (e.g., `rate_limit`, `billing_error`).

### Bidirectional Streaming
For real-time input AND output streaming:
```
claude -p --input-format stream-json --output-format stream-json --verbose --replay-user-messages
```
Send the user messages as JSON lines on stdin. `--replay-user-messages` re-emits user messages on stdout for acknowledgment.

### Piped Input
```
# Pipe a file for analysis
terminal(command="cat src/auth.py | claude -p 'Review this code for bugs' --max-turns 1", timeout=60)

# Pipe multiple files
terminal(command="cat src/*.py | claude -p 'Find all TODO comments' --max-turns 1", timeout=60)

# Scope a Git change before piping patches into Claude
terminal(command="git diff HEAD~3 --stat && git diff HEAD~3 --name-only", timeout=60)
# After selecting a bounded file scope:
terminal(command="git diff HEAD~3 -- src/auth.py | claude -p 'Summarize these changes' --max-turns 1", timeout=60)
```

### JSON Schema for Structured Extraction
```
terminal(command="claude -p 'List all functions in src/' --output-format json --json-schema '{\"type\":\"object\",\"properties\":{\"functions\":{\"type\":\"array\",\"items\":{\"type\":\"string\"}}},\"required\":[\"functions\"]}' --max-turns 5", workdir="/project", timeout=90)
```

Parse `structured_output` from the JSON result. Claude validates output against the schema before returning.

### Session Continuation
```
# Start a task
terminal(command="claude -p 'Start refactoring the database layer' --output-format json --max-turns 10 > ~/.hermes/cache/scratch/session.json", workdir="/project", timeout=180)

# Resume with session ID
terminal(command="claude -p 'Continue and add connection pooling' --resume $(cat ~/.hermes/cache/scratch/session.json | python3 -c 'import json,sys; print(json.load(sys.stdin)[\"session_id\"])') --max-turns 5", workdir="/project", timeout=120)

# Or resume the most recent session in the same directory
terminal(command="claude -p 'What did you do last time?' --continue --max-turns 1", workdir="/project", timeout=30)

# Fork a session (new ID, keeps history)
terminal(command="claude -p 'Try a different approach' --resume <id> --fork-session --max-turns 10", workdir="/project", timeout=120)
```

### Hermes Controller Repair Loop

When Hermes is orchestrating a bounded coding task through Claude Code print mode, do not treat `Reached max turns` as a failed pattern by default. Often Claude has already created a mostly-correct partial implementation.

Recommended controller sequence:
1. inspect repo state after the first pass (`git status --porcelain=v1`, key files changed)
2. verify outside Claude with a real targeted test, then the broader suite
3. if verification fails, send Claude the **exact failing command and traceback/output** and ask for the smallest fix needed
4. re-run verification independently before reporting success

This produces a stronger orchestration story than a blind retry loop: Hermes scopes, Claude codes, Hermes verifies, Claude repairs, Hermes confirms.

Important shell-safety note: if your repair prompt includes markdown backticks, inline code, or tracebacks, do not paste it raw into a double-quoted shell string. The shell may interpret backticks before `claude -p` runs. Prefer a heredoc/file-fed prompt or plain-text failure transcript with backticks removed.

For a reusable write-up and safer prompt shape, see `references/hermes-controller-repair-loop.md`.

### Bare Mode for CI/Scripting
```
terminal(command="claude --bare -p 'Run all tests and report failures' --allowedTools 'Read,Bash' --max-turns 10", workdir="/project", timeout=180)
```

`--bare` skips hooks, skills, custom commands, subagents, MCP discovery, auto memory and CLAUDE.md. Fastest startup. Claude has only Bash, file read and file edit tools. `Bash` in the example pre-approves every shell command; narrow it (for example `Bash(npm test *)`) outside a disposable CI runner. Requires `ANTHROPIC_API_KEY` (skips OAuth).

To selectively load context in bare mode:
| To load | Flag |
|---------|------|
| System prompt additions | `--append-system-prompt "text"` or `--append-system-prompt-file path` |
| Settings | `--settings <file-or-json>` |
| MCP servers | `--mcp-config <file-or-json>` |
| Custom agents | `--agents '<json>'` |

### Fallback Model for Overload
```
terminal(command="claude -p 'task' --fallback-model haiku --max-turns 5", timeout=90)
```
Automatically falls back to the specified model when the default is overloaded or unavailable. Accepts a comma-separated list tried in order (`--fallback-model sonnet,haiku`).

## Complete CLI Flags Reference

### Session & Environment
| Flag | Effect |
|------|--------|
| `-p, --print` | Non-interactive one-shot mode (exits when done) |
| `-c, --continue` | Resume most recent conversation in current directory |
| `-r, --resume <id>` | Resume specific session by ID or name (interactive picker if no ID) |
| `--fork-session` | When resuming, create new session ID instead of reusing original |
| `--session-id <uuid>` | Use a specific UUID for the conversation |
| `--no-session-persistence` | Don't save session to disk (print mode only) |
| `--add-dir <paths...>` | Grant Claude access to additional working directories |
| `-w, --worktree [name]` | Run in an isolated git worktree at `.claude/worktrees/<name>` |
| `--tmux` | Create a tmux session for the worktree (requires `--worktree`) |
| `--ide` | Auto-connect to a valid IDE on startup |
| `--chrome` / `--no-chrome` | Enable/disable Chrome browser integration for web testing |
| `--from-pr [number]` | Open the session picker filtered to sessions linked to that PR (it does not load the PR) |
| `--file <specs...>` | File resources to download at startup (format: `file_id:relative_path`) |

### Model & Performance
| Flag | Effect |
|------|--------|
| `--model <alias>` | Model selection: `fable`, `opus`, `sonnet`, `haiku`, `opusplan`, or a full name like `claude-sonnet-5-6` (aliases move to new versions; full names pin one) |
| `--effort <level>` | Reasoning depth: `low`, `medium`, `high`, `xhigh`, `max` or `ultracode` (levels depend on the model) |
| `--max-turns <n>` | Limit agentic loops (print mode only; prevents runaway) |
| `--max-budget-usd <n>` | Cap API spend in dollars (print mode only) |
| `--fallback-model <models>` | Auto-fallback when the default model is overloaded; comma-separated list |
| `--betas <betas...>` | Beta headers to include in API requests (API key users only) |

### Permission & Safety
| Flag | Effect |
|------|--------|
| `--dangerously-skip-permissions` | Opt-in only: turns off permission prompts and most safety checks (file writes, bash, network). Container, VM or sandbox runtime only; see "Opt-in" above |
| `--allow-dangerously-skip-permissions` | Make bypass selectable later in the session without starting in it. Same rule as above |
| `--permission-mode <mode>` | `default` (alias `manual`), `acceptEdits`, `plan`, `auto`, `dontAsk`, `bypassPermissions` (the same bypass as `--dangerously-skip-permissions`) |
| `--permission-prompts none` | Print mode: deny anything that would prompt instead of waiting for a host to answer |
| `--restricted` | Take away the tools that run code (Bash and others) and WebFetch unless `--tools` names them |
| `--allowedTools <tools...>` | Pre-approve specific tools (comma or space-separated). The others stay available; use `--tools` to limit them |
| `--disallowedTools <tools...>` | Deny specific tools or patterns |
| `--tools <tools...>` | Override built-in tool set (`""` = none, `"default"` = all, or tool names) |

### Output & Input Format
| Flag | Effect |
|------|--------|
| `--output-format <fmt>` | `text` (default), `json` (single result object), `stream-json` (newline-delimited) |
| `--input-format <fmt>` | `text` (default) or `stream-json` (real-time streaming input) |
| `--json-schema <schema>` | Force structured JSON output matching a schema |
| `--verbose` | Full turn-by-turn output |
| `--include-partial-messages` | Include partial message chunks as they arrive (stream-json + print) |
| `--replay-user-messages` | Re-emit user messages on stdout (stream-json bidirectional) |

### System Prompt & Context
| Flag | Effect |
|------|--------|
| `--append-system-prompt <text>` | **Add** to the default system prompt (preserves built-in capabilities) |
| `--append-system-prompt-file <path>` | **Add** file contents to the default system prompt |
| `--system-prompt <text>` | **Replace** the entire system prompt (use --append instead usually) |
| `--system-prompt-file <path>` | **Replace** the system prompt with file contents |
| `--bare` | Skip hooks, plugins, MCP discovery, CLAUDE.md, OAuth (fastest startup) |
| `--agents '<json>'` | Define custom subagents dynamically as JSON |
| `--mcp-config <path>` | Load MCP servers from JSON file (repeatable) |
| `--strict-mcp-config` | Only use MCP servers from `--mcp-config`, ignoring all other MCP configs |
| `--settings <file-or-json>` | Load additional settings from a JSON file or inline JSON |
| `--setting-sources <sources>` | Comma-separated sources to load: `user`, `project`, `local` |
| `--plugin-dir <path>` | Load a plugin from a directory or `.zip` for this session only (repeat the flag for more) |
| `--disable-slash-commands` | Disable all skills/slash commands |

### Debugging
| Flag | Effect |
|------|--------|
| `-d, --debug[=filter]` | Enable debug logging. A filter works only with `=`: `--debug='api,hooks'`, `--debug='!file'` |
| `--safe-mode` | Start with hooks, skills, plugins, MCP and CLAUDE.md off to test a broken configuration |
| `--debug-file <path>` | Write debug logs to file (implicitly enables debug mode) |

### Agent Teams
| Flag | Effect |
|------|--------|
| `--teammate-mode <mode>` | How agent teams display: `in-process` (default), `auto`, `tmux`, or `iterm2` |
| `--brief` | Turn on the `SendUserMessage` tool, which Claude uses to message the user |

### Tool Name Syntax for --allowedTools / --disallowedTools
```
Read                    # All file reading
Edit                    # File editing (existing files)
Write                   # File creation (new files)
Bash                    # All shell commands
Bash(git *)             # Only git commands
Bash(git commit *)      # Only git commit commands
Bash(npm run lint:*)    # Pattern matching with wildcards
WebSearch               # Web search capability
WebFetch                # Web page fetching
mcp__<server>__<tool>   # Specific MCP tool
```

## Node/TypeScript App Embedding

When Claude Code is being used *inside* a Node/TypeScript application rather than as a human-operated coding session, also load `references/node-typescript-cli-integration.md`.

Key rule: `@anthropic-ai/claude-code` is the CLI and has no importable API. For `query()` in app code, install `@anthropic-ai/claude-agent-sdk`. If you only have the CLI, call `claude -p --output-format json <prompt>` through a small typed subprocess adapter, parse the JSON `result` field, and provide a deterministic fallback when Claude is unavailable.

## Settings & Configuration

### Settings Hierarchy (highest to lowest priority)
1. **Managed settings** — set by an organization; nothing below overrides them
2. **CLI flags** (including `--settings`)
3. **Local project:** `.claude/settings.local.json` (personal, gitignored)
4. **Project:** `.claude/settings.json` (shared, git-tracked)
5. **User:** `~/.claude/settings.json` (global)

Permission lists merge across levels instead of replacing each other.

### Permissions in Settings
```json
{
  "permissions": {
    "allow": ["Bash(npm run lint:*)", "WebSearch", "Read"],
    "ask": ["Edit(*.ts)", "Bash(git push *)"],
    "deny": ["Read(.env)", "Bash(rm -rf *)"]
  }
}
```

File rules use `Edit(path)` and `Read(path)`; a `Write(path)` rule is accepted but never matches. `Bash(...)` patterns match command text, and the same command can be spelled another way, so treat them as a guard against mistakes, not a security boundary.

### Memory Files (CLAUDE.md) Hierarchy
1. **Global:** `~/.claude/CLAUDE.md` — applies to all projects
2. **Project:** `./CLAUDE.md` — project-specific context (git-tracked)
3. **Local:** `./CLAUDE.local.md` — personal project notes (add it to `.gitignore`)

To save something to memory, ask Claude to remember it or edit the files with `/memory`.

## Interactive Session: Slash Commands

### Session & Context
| Command | Purpose |
|---------|---------|
| `/help` | Show all commands (including custom and MCP commands) |
| `/compact [focus]` | Compress context to save tokens; CLAUDE.md survives compaction. E.g., `/compact focus on auth logic` |
| `/clear` | Wipe conversation history for a fresh start |
| `/context` | Visualize context usage as a colored grid with optimization tips |
| `/usage` (alias `/cost`) | Show session cost, plan limits and activity stats |
| `/resume` | Switch to or resume a different session |
| `/rewind` | Revert to a previous checkpoint in conversation or code |
| `/btw <question>` | Ask a side question without adding to context cost |
| `/status` | Show version, connectivity, and session info |
| `/tasks` | View and manage background work in the session (`Ctrl+T` toggles the to-do checklist) |
| `/exit` or `Ctrl+D` | End session |

### Development & Review
| Command | Purpose |
|---------|---------|
| `/code-review` (alias `/review`) | Review the current diff, or a PR number, branch or path |
| `/security-review` | Perform security analysis of current changes |
| `/plan [description]` | Have Claude write a plan before it starts the work |
| `/loop [interval] [prompt]` | Run a prompt repeatedly within the session |
| `/batch <instruction>` | Split a large change across parallel worktrees |

### Configuration & Tools
| Command | Purpose |
|---------|---------|
| `/model [model]` | Switch models and save the choice as the default (use arrow keys to adjust effort) |
| `/effort [level]` | Set reasoning effort: `low`, `medium`, `high`, `xhigh`, `max`, or `auto` |
| `/init` | Create a CLAUDE.md file for project memory |
| `/memory` | Open CLAUDE.md for editing |
| `/config` | Open interactive settings configuration |
| `/permissions` | View/update tool permissions |
| `/mcp` | Interactive UI to manage MCP servers |
| `/add-dir` | Add additional working directories (useful for monorepos) |
| `/voice [hold\|tap\|off]` | Voice dictation (hold or tap Space to record) |
| `/release-notes` | Interactive picker for version release notes |

### Custom Slash Commands
Skills are the current format; command files still work. Create `.claude/commands/<name>.md` (project-shared) or `~/.claude/commands/<name>.md` (personal):

```markdown
# .claude/commands/deploy.md
Run the deploy pipeline:
1. Run all tests
2. Build the Docker image
3. Push to registry
4. Update the $ARGUMENTS environment (default: staging)
```

Usage: `/deploy production` — `$ARGUMENTS` is replaced with the user's input.

### Skills (Natural Language Invocation)
Each skill is a folder with a `SKILL.md` file. Claude loads it when the task matches its `description`, and you can also run it as `/database-migration`:

```markdown
# File: .claude/skills/database-migration/SKILL.md
---
name: database-migration
description: Create or modify database migrations with Alembic.
---
When asked to create or modify database migrations:
1. Use Alembic for migration generation
2. Always create a rollback function
3. Test migrations against a local database copy
```

## Interactive Session: Keyboard Shortcuts

### General Controls
| Key | Action |
|-----|--------|
| `Ctrl+C` | Cancel current input or generation |
| `Ctrl+D` | Exit session (press twice) |
| `Ctrl+R` | Reverse search command history |
| `Ctrl+B` | Background a running task |
| `Ctrl+V` | Paste image into conversation |
| `Ctrl+O` | Toggle the transcript viewer (detailed tool use) |
| `Ctrl+G` or `Ctrl+X Ctrl+E` | Open prompt in external editor |
| `Esc` | Interrupt the current response or tool call |
| `Esc Esc` | Clear the draft; on an empty prompt, rewind conversation or code |

### Mode Toggles
| Key | Action |
|-----|--------|
| `Shift+Tab` | Cycle permission modes (Manual → acceptEdits → plan, plus others you enabled) |
| `Alt+P` | Switch model |
| `Alt+T` | Toggle thinking mode |
| `Alt+O` | Toggle Fast Mode |

### Multiline Input
| Key | Action |
|-----|--------|
| `\` + `Enter` | Quick newline |
| `Shift+Enter` | Newline (alternative) |
| `Ctrl+J` | Newline (alternative) |

### Input Prefixes
| Prefix | Action |
|--------|--------|
| `!` | Run a shell command directly (e.g., `!npm test`); its output goes to Claude, which then responds |
| `@` | Reference files/directories with autocomplete (e.g., `@./src/api/`) |
| `/` | Slash commands |

### Pro Tip: "ultrathink"
Put `ultrathink` in a prompt to ask for deeper reasoning on that one turn. In the terminal prompt it can also raise the turn to `xhigh` effort. It does not change the session's `/effort` setting, and phrases like "think hard" are not keywords.

## PR Review Pattern

### Quick Review (Print Mode)
```
# Inspect compact scope first.
terminal(command="cd /path/to/repo && git diff main...feature-branch --stat && git diff main...feature-branch --name-only", timeout=60)
# Then send a bounded, selected file scope to Claude.
terminal(command="cd /path/to/repo && git diff main...feature-branch -- src/auth/login.py | claude -p 'Review this diff for bugs, security issues, and style problems. Be thorough.' --max-turns 1", timeout=60)
```

### Deep Review (Interactive + Worktree)
```
terminal(command="tmux new-session -d -s review -x 140 -y 40")
terminal(command="tmux send-keys -t review 'cd /path/to/repo && claude -w pr-review' Enter")
terminal(command="sleep 5 && tmux capture-pane -t review -p")  # If the trust dialog shows and the repo is trusted, send Enter
terminal(command="tmux send-keys -t review 'Review all changes vs main. Check for bugs, security issues, race conditions, and missing tests.' Enter")
terminal(command="sleep 30 && tmux capture-pane -t review -p -S -60")
```

### PR Review from Number
```
# Pipe the PR diff in (needs an authenticated gh)
terminal(command="gh pr diff 42 | claude -p 'Review this PR diff for bugs and security issues' --max-turns 1", workdir="/path/to/repo", timeout=120)

# Or check the PR out into .claude/worktrees/pr-42 and review with full context
terminal(command="claude -w '#42' -p 'Review this PR against main' --allowedTools 'Read,Bash(git diff *),Bash(git log *)' --max-turns 10", workdir="/path/to/repo", timeout=300)
```
A PR from someone else is untrusted input. For a fork PR, prefer the piped diff: a checked-out PR can carry its own hooks and `.mcp.json`, which print mode runs without asking.

### Claude Worktree with tmux
```
terminal(command="claude -w feature-x --tmux", workdir="/path/to/repo")
```
Creates an isolated git worktree at `.claude/worktrees/feature-x` AND a tmux session for it. Uses iTerm2 native panes when available; add `--tmux=classic` for traditional tmux.

## Parallel Claude Instances

Run multiple independent Claude tasks simultaneously. Give tasks that edit the same files their own worktree (`claude -w <name>`). `Bash` in Task 2 pre-approves every shell command; narrow it to the test command when you know it:

```
# Task 1: Fix backend
terminal(command="tmux new-session -d -s task1 -x 140 -y 40 && tmux send-keys -t task1 'cd ~/project && claude -p \"Fix the auth bug in src/auth.py\" --allowedTools \"Read,Edit\" --max-turns 10' Enter")

# Task 2: Write tests
terminal(command="tmux new-session -d -s task2 -x 140 -y 40 && tmux send-keys -t task2 'cd ~/project && claude -p \"Write integration tests for the API endpoints\" --allowedTools \"Read,Write,Bash\" --max-turns 15' Enter")

# Task 3: Update docs
terminal(command="tmux new-session -d -s task3 -x 140 -y 40 && tmux send-keys -t task3 'cd ~/project && claude -p \"Update README.md with the new API endpoints\" --allowedTools \"Read,Edit\" --max-turns 5' Enter")

# Monitor all
terminal(command="sleep 30 && for s in task1 task2 task3; do echo '=== '$s' ==='; tmux capture-pane -t $s -p -S -5 2>/dev/null; done")
```

## CLAUDE.md — Project Context File

Claude Code auto-loads `CLAUDE.md` from the project root and the directories above it (or `AGENTS.md` in its place). Use it to persist project context:

```markdown
# Project: My API

## Architecture
- FastAPI backend with SQLAlchemy ORM
- PostgreSQL database, Redis cache
- pytest for testing with 90% coverage target

## Key Commands
- `make test` — run full test suite
- `make lint` — ruff + mypy
- `make dev` — start dev server on :8000

## Code Standards
- Type hints on all public functions
- Docstrings in Google style
- 2-space indentation for YAML, 4-space for Python
- No wildcard imports
```

**Be specific.** Instead of "Write good code", use "Use 2-space indentation for JS" or "Name test files with `.test.ts` suffix." Specific instructions save correction cycles.

### Rules Directory (Modular CLAUDE.md)
For projects with many rules, use the rules directory instead of one massive CLAUDE.md:
- **Project rules:** `.claude/rules/*.md` — team-shared, git-tracked
- **User rules:** `~/.claude/rules/*.md` — personal, global

Each `.md` file in the rules directory is loaded as additional context. This is cleaner than cramming everything into a single CLAUDE.md.

### Auto-Memory
Claude automatically stores learned project context in `~/.claude/projects/<project>/memory/`.
- **Limit:** the first 200 lines or 25KB of `MEMORY.md` load at session start; topic files load on demand
- This is separate from CLAUDE.md — it's Claude's own notes about the project, accumulated across sessions

## Custom Subagents

Define specialized agents in `.claude/agents/` (project), `~/.claude/agents/` (personal), or via `--agents` CLI flag (session):

### Agent Location Priority
1. Managed settings — organization-wide
2. `--agents` CLI flag — session-specific, dynamic
3. `.claude/agents/` — project-level, team-shared
4. `~/.claude/agents/` — user-level, personal

### Creating an Agent
```markdown
# .claude/agents/security-reviewer.md
---
name: security-reviewer
description: Security-focused code review
model: opus
tools: [Read, Bash]
---
You are a senior security engineer. Review code for:
- Injection vulnerabilities (SQL, XSS, command injection)
- Authentication/authorization flaws
- Secrets in code
- Unsafe deserialization
```

Invoke via: `@security-reviewer review the auth module`

### Dynamic Agents via CLI
```
terminal(command="claude --agents '{\"reviewer\": {\"description\": \"Reviews code\", \"prompt\": \"You are a code reviewer focused on performance\"}}' -p 'Use @reviewer to check auth.py'", timeout=120)
```

Claude can orchestrate multiple agents: "Use @db-expert to optimize queries, then @security to audit the changes."

## Hooks — Automation on Events

Configure in `.claude/settings.json` (project) or `~/.claude/settings.json` (global):

```json
{
  "hooks": {
    "PostToolUse": [{
      "matcher": "Edit|Write",
      "hooks": [{"type": "command", "command": "f=$(jq -r '.tool_input.file_path'); case \"$f\" in *.py) ruff check --fix \"$f\";; esac"}]
    }],
    "PreToolUse": [{
      "matcher": "Bash",
      "hooks": [{"type": "command", "command": "c=$(jq -er '.tool_input.command') || { echo 'cannot read hook input' >&2; exit 2; }; if printf '%s' \"$c\" | grep -qE 'rm +-(rf|fr)'; then echo 'Blocked: recursive force delete' >&2; exit 2; fi"}]
    }],
    "Stop": [{
      "hooks": [{"type": "command", "command": "echo 'Claude finished a response' >> ~/.hermes/cache/scratch/claude-activity.log"}]
    }]
  }
}
```

A matcher selects tool names (`Bash`, `Edit|Write`), not file patterns. Hooks run as your user with no prompt, so review any hook that comes with a repository.

### Common Hook Events
The [hooks reference](https://code.claude.com/docs/en/hooks) lists all of them, including `PermissionRequest`, `PostToolUseFailure` and `SubagentStart`.

| Hook | When it fires | Common use |
|------|--------------|------------|
| `UserPromptSubmit` | Before Claude processes a user prompt | Input validation, logging |
| `PreToolUse` | Before tool execution | Security gates, block dangerous commands (exit 2 = block) |
| `PostToolUse` | After a tool finishes | Auto-format code, run linters |
| `Notification` | On permission requests or input waits | Desktop notifications, alerts |
| `Stop` | When Claude finishes a response | Completion logging, status updates |
| `SubagentStop` | When a subagent completes | Agent orchestration |
| `PreCompact` | Before context compaction | Backup session transcripts |
| `SessionStart` | When a session begins or resumes | Load dev context (e.g., `git status --porcelain=v1`) |
| `SessionEnd` | When a session terminates | Cleanup, archiving |

### Hook Input
A command hook gets the event as JSON on **stdin** (read it with `jq`), not in environment variables. Tool events carry `tool_name` and `tool_input`, for example `tool_input.command` for Bash and `tool_input.file_path` for file tools. The one variable to rely on is `CLAUDE_PROJECT_DIR`, the directory the session started in. To block a call, exit with code 2 and write the reason to **stderr**; other exit codes do not block.

Older examples read `$CLAUDE_TOOL_INPUT`. Claude Code does not set that variable, so those hooks never block anything. Use this pattern, which reads stdin and also blocks when the input can't be read:

```json
{
  "hooks": {
    "PreToolUse": [{
      "matcher": "Bash",
      "hooks": [{"type": "command", "command": "c=$(jq -er '.tool_input.command') || { echo 'cannot read hook input' >&2; exit 2; }; if printf '%s' \"$c\" | grep -qE 'git push.*--force'; then echo 'Blocked: force push' >&2; exit 2; fi"}]
    }]
  }
}
```

A text match catches common mistakes only. Use a container or VM for a real boundary.

### Security Hook Examples
```json
{
  "hooks": {
    "PreToolUse": [{
      "matcher": "Bash",
      "hooks": [{"type": "command", "command": "c=$(jq -er '.tool_input.command') || { echo 'cannot read hook input' >&2; exit 2; }; if printf '%s' \"$c\" | grep -qE 'rm +-(rf|fr)|git push.*--force|:\\(\\) *\\{ *:'; then echo 'Blocked: dangerous command' >&2; exit 2; fi"}]
    }]
  }
}
```

## MCP Integration

Add external tool servers for databases, APIs, and services:

```
# GitHub (hosted server, read-only endpoint). The header value is saved in ~/.claude.json,
# so use a fine-grained token with only the access you need
terminal(command="claude mcp add -s user --transport http github https://api.githubcopilot.com/mcp/readonly --header \"Authorization: Bearer $GITHUB_PERSONAL_ACCESS_TOKEN\"", timeout=30)

# PostgreSQL queries (use a read-only database user)
terminal(command="claude mcp add -s local postgres -- npx -y @bytebase/dbhub --dsn postgresql://readonly@localhost:5432/mydb", timeout=30)

# Browser for web testing
terminal(command="claude mcp add playwright -- npx -y @playwright/mcp@latest", timeout=30)
```

### MCP Scopes
| Flag | Scope | Storage |
|------|-------|---------|
| `-s user` | Global (all projects) | `~/.claude.json` |
| `-s local` (default) | This project (personal) | `~/.claude.json`, under the project's path |
| `-s project` | This project (team-shared) | `.mcp.json` in the project root (git-tracked, so no secrets) |

### MCP in Print/CI Mode
```
terminal(command="claude --bare -p 'Query database' --mcp-config mcp-servers.json --strict-mcp-config", timeout=60)
```
`--strict-mcp-config` ignores all MCP servers except those from `--mcp-config`.

Reference MCP resources in chat: `@github:issue://123`

### MCP Limits & Tuning
- **Descriptions:** server instructions and upfront tool descriptions are cut at 4,096 characters; descriptions loaded through tool search at 16,384
- **Result size:** text results over 50,000 characters go to a file; a server can raise that per tool with `_meta["anthropic/maxResultSizeChars"]`, up to 500,000
- **Output tokens:** `export MAX_MCP_OUTPUT_TOKENS=50000` — change the limit on MCP output (default 25,000)
- **Transports:** `stdio` (local process), `http` (remote), `sse` (deprecated; use `http` where the server offers it)

## Monitoring Interactive Sessions

### Reading the TUI Status
```
# Periodic capture to check if Claude is still working or waiting for input
terminal(command="tmux capture-pane -t dev -p -S -10")
```

Look for these indicators:
- `❯` at bottom = waiting for your input (Claude is done or asking a question)
- `●` lines = Claude is actively using tools (reading, writing, running commands)
- `⏵⏵ bypass permissions on` = status bar showing permissions mode
- `◐ medium · /effort` = current effort level in status bar
- `ctrl+o to expand` = tool output was truncated (can be expanded interactively)

### Context Window Health
Use `/context` in interactive mode to see a colored grid of context usage. Claude Code compacts automatically near the limit. Run `/compact <focus>` yourself at a natural break, before the window is nearly full, and `/clear` between unrelated tasks.

## Environment Variables

| Variable | Effect |
|----------|--------|
| `ANTHROPIC_API_KEY` | API key; with `-p` it is always used instead of the subscription login |
| `CLAUDE_CODE_EFFORT_LEVEL` | Effort: `low`, `medium`, `high`, `xhigh`, or `max`; overrides `--effort` and `/effort` |
| `MAX_THINKING_TOKENS` | Fixed thinking budget; only for models without adaptive reasoning (`0` turns thinking off on models that allow it) |
| `MAX_MCP_OUTPUT_TOKENS` | Cap output from MCP servers (default 25000) |
| `CLAUDE_CODE_NO_FLICKER=1` | Enable alt-screen rendering to eliminate terminal flicker |
| `CLAUDE_CODE_SUBPROCESS_ENV_SCRUB` | Strip credentials from sub-processes for security |

## Cost & Performance Tips

1. **Use `--max-turns`** in print mode to prevent runaway loops. Start with 5-10 for most tasks.
2. **Use `--max-budget-usd`** for cost caps. The check uses an estimate and spend can pass the cap, so leave headroom.
3. **Use `--effort low`** for simple tasks (faster, cheaper). `high`, `xhigh` or `max` for complex reasoning.
4. **Use `--bare`** for CI/scripting to skip plugin/hook discovery overhead.
5. **Use `--tools`** to limit which tools exist (e.g., `--tools Read` for reviews) and `--allowedTools` to pre-approve only what's needed.
6. **Use `/compact`** in interactive sessions when context gets large.
7. **Pipe input** instead of having Claude read files when you just need analysis of known content.
8. **Use `--model haiku`** for simple tasks (cheaper) and `--model opus` for complex multi-step work.
9. **Use `--fallback-model haiku`** in print mode to gracefully handle model overload.
10. **Start new sessions for distinct tasks** — fresh context is more efficient.
11. **Use `--no-session-persistence`** in CI to avoid accumulating saved sessions on disk.

## Pitfalls & Gotchas

1. **Interactive mode REQUIRES tmux** — Claude Code is a full TUI app. Using `pty=true` alone in Hermes terminal works but tmux gives you `capture-pane` for monitoring and `send-keys` for input, which is essential for orchestration.
2. **The `--dangerously-skip-permissions` warning defaults to "No, exit"** — that is the safe answer. Send Down then Enter only when the user opted into the bypass in an isolated environment. Print mode (`-p`) shows no warning at all.
3. **A very low `--max-budget-usd` stops the run early** — the run ends with `error_max_budget_usd`.
4. **`--max-turns` is print-mode only** — ignored in interactive sessions.
5. **Claude may use `python` instead of `python3`** — on systems without a `python` symlink, Claude's bash commands will fail on first try but it self-corrects.
6. **Session resumption requires same directory** — `--continue` finds the most recent session for the current working directory.
7. **`--json-schema` needs enough `--max-turns`** — Claude must read files before producing structured output, which takes multiple turns.
8. **Trust dialog only appears once per directory** — first-time only, then cached.
9. **Background tmux sessions persist** — always clean up with `tmux kill-session -t <name>` when done.
10. **Some slash commands need the terminal UI** — in `-p` mode, skills and custom commands work (start the prompt with `/name`), but UI commands such as `/login` do not.
11. **`--bare` skips OAuth** — requires `ANTHROPIC_API_KEY` env var or an `apiKeyHelper` in settings.
12. **Long sessions lose detail** — compaction summarizes earlier turns. Monitor with `/context` and use `/compact` or a new session at natural breaks.
13. **`@anthropic-ai/claude-code` is only the CLI** — to embed Claude in a Node/TypeScript app, import `query` from `@anthropic-ai/claude-agent-sdk`, or shell out to `claude -p --output-format json` and parse the final `result` field.

## Rules for Hermes Agents

1. **Prefer print mode (`-p`) for single tasks** — cleaner, no dialog handling, structured output
2. **Use tmux for multi-turn interactive work** — the only reliable way to orchestrate the TUI
3. **Always set `workdir`** — keep Claude focused on the right project directory
4. **Set `--max-turns` in print mode** — prevents infinite loops and runaway costs
5. **Monitor tmux sessions** — use `tmux capture-pane -t <session> -p -S -50` to check progress
6. **Look for the `❯` prompt** — indicates Claude is waiting for input (done or asking a question)
7. **Clean up tmux sessions** — kill them when done to avoid resource leaks
8. **Report results to user** — after completion, summarize what Claude did and what changed
9. **Don't kill slow sessions** — Claude may be doing multi-step work; check progress instead
10. **Pre-approve narrowly with `--allowedTools`** — and never add `--dangerously-skip-permissions` on your own; it needs the user's request and an isolated environment
