# Claude / Anthropic SDK Reference

## Overview

Anthropic is a strong fit when you want a **custom coding-agent core** with explicit model turns, tool-use loops, and careful control over behavior.

For coding-agent work, think in four layers:

1. **Claude API + official SDKs** — the main programmable surface for custom coding agents.
2. **Claude Agent SDK** — Claude Code as a Python or TypeScript library, with built-in file, search, shell and edit tools, permissions, hooks and sessions.
3. **Claude Code** — Anthropic's coding-agent CLI for repo-native workflows.
4. **MCP ecosystem** — a tool/resource integration layer that is highly relevant to repo-aware agents.

Start with the **Claude API plus official SDKs** when you want to own the loop. Start with the **Claude Agent SDK** when you want the loop and the coding tools ready-made inside your app.

## Best Fit

Choose Claude / Anthropic when:
- You want a strong direct-provider coding-agent implementation.
- You need explicit tool-use loops rather than a fully abstracted runtime.
- You are building debugging, patching, test-fixing, or review agents where reasoning quality matters.
- You want direct control over prompts, tool schemas, retries, and verification.

Less ideal when:
- You want a hosted agent platform rather than a library in your own process.
- You need a multi-provider routing layer more than a direct SDK.
- You want to avoid implementing your own loop and tool execution; use the Claude Agent SDK for that.

## Core Primitives

The important primitives are:
- **messages / turns**
- **system instructions**
- **tool definitions**
- **tool use requests**
- **tool results**
- **streaming**
- **model selection**
- **usage accounting**

The core coding-agent pattern is:
1. Send coding task + tools.
2. Model responds with text and/or tool request.
3. Execute tool externally.
4. Return tool result.
5. Repeat until final patch or action plan.

This means the SDK is not the whole coding agent. You still own:
- repo access
- execution
- permissions
- retries
- state management
- verification

## Best Architecture Pattern

Use Claude SDKs when you want a **deliberate, inspectable coding loop**.

Recommended shape:
- model layer: Claude API
- repo layer: search/read/diff tools
- execution layer: test/lint/build commands
- edit layer: patch/write tools
- policy layer: approvals and restrictions
- verification layer: evidence-based success checks

This is especially strong for coding agents where you do not want hidden automation.

## Minimal Example Sketch

These sketches show one request and the tool handlers. They do not include the loop that sends tool results back. The starter templates do, and they also ask a person before a write or a test run.

`run_tests` executes repository code, including code the model just wrote. Run it in a container or VM without credentials.

### Python coding-agent loop
```python
import subprocess
from pathlib import Path

from anthropic import Anthropic

client = Anthropic()
ROOT = Path.cwd().resolve()

def read_file(path: str) -> str:
    full = (ROOT / path).resolve()
    if not full.is_relative_to(ROOT):
        return "error: path escapes the repo"
    return full.read_text(encoding="utf-8")

def run_tests(scope: str = "") -> str:
    if scope.startswith(("-", "@")):  # would be read as a pytest option or argument file
        return "error: scope must be a test path or node id"
    cmd = ["pytest", *([scope] if scope else [])]
    result = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=300)
    return f"exit={result.returncode}\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"

tools = [
    {
        "name": "read_file",
        "description": "Read a source file from the repo",
        "input_schema": {
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "required": ["path"]
        }
    },
    {
        "name": "run_tests",
        "description": "Run targeted tests",
        "input_schema": {
            "type": "object",
            "properties": {"scope": {"type": "string"}}
        }
    }
]

resp = client.messages.create(
    model="claude-opus-5-6",
    max_tokens=16000,
    system="You are a careful coding agent. Read code, propose minimal fixes, and verify with tests.",
    messages=[
        {"role": "user", "content": "Fix the failing parser tests with the smallest safe patch."}
    ],
    tools=tools,
)
```

### TypeScript coding-agent loop
```ts
import Anthropic from "@anthropic-ai/sdk";
import { execFileSync } from "node:child_process";
import { readFileSync, realpathSync } from "node:fs";
import path from "node:path";

const client = new Anthropic({ apiKey: process.env.ANTHROPIC_API_KEY });

const ROOT = realpathSync(process.cwd());

function readFile(file: string): string {
  const full = realpathSync(path.resolve(ROOT, file));
  const relative = path.relative(ROOT, full);
  if (relative.split(path.sep)[0] === ".." || path.isAbsolute(relative)) {
    return "error: path escapes the repo";
  }
  return readFileSync(full, "utf8");
}

function runTests(scope = ""): string {
  // Never build a shell string from model output: pass an argument list.
  if (/^[-@]/.test(scope)) return "error: scope must be a test path or node id";
  try {
    return execFileSync("pytest", scope ? [scope] : [], { cwd: ROOT, encoding: "utf8", timeout: 300_000 });
  } catch (err: any) {
    return String(err.stdout || "") + "\n" + String(err.stderr || err.message || "");
  }
}

const response = await client.messages.create({
  model: "claude-opus-5-6",
  max_tokens: 16000,
  system: "You are a careful coding agent. Make minimal edits and verify them.",
  messages: [
    { role: "user", content: "Investigate the failing auth tests and propose the smallest safe fix." }
  ],
  tools: [
    {
      name: "read_file",
      description: "Read a repo file",
      input_schema: {
        type: "object",
        properties: { path: { type: "string" } },
        required: ["path"]
      }
    },
    {
      name: "run_tests",
      description: "Run targeted tests",
      input_schema: {
        type: "object",
        properties: { scope: { type: "string" } }
      }
    }
  ]
});
```

### Claude Agent SDK (Python)

Install with `pip install claude-agent-sdk` (Python 3.10+), or `npm install @anthropic-ai/claude-agent-sdk` for TypeScript.

```python
import asyncio
from claude_agent_sdk import ClaudeAgentOptions, ResultMessage, query

async def main() -> None:
    options = ClaudeAgentOptions(
        allowed_tools=["Read", "Glob", "Grep"],  # approved without asking
        permission_mode="dontAsk",  # anything else that would prompt is denied
    )
    async for message in query(prompt="Explain why the parser tests fail.", options=options):
        if isinstance(message, ResultMessage):
            print(message.subtype, message.result)

asyncio.run(main())
```

This agent cannot edit files. To allow edits, handle approvals in a `can_use_tool` callback. `allowed_tools` only pre-approves tools; it does not limit `permission_mode="bypassPermissions"`, so do not use that mode outside a sandbox.

### Implementation notes
- `max_tokens` is required on every Messages API request.
- Start with read/search/test tools before allowing broad write access.
- Make the model produce a small hypothesis before editing.
- Verify every patch with targeted commands.
- Keep test output structured enough to feed back into the next turn.

## Common Pitfalls

1. **Treating the SDK like a complete runtime**
   You still need your own coding loop and guardrails.

2. **Poor tool schemas**
   Vague tool inputs lead to poor tool use.

3. **No verification layer**
   The model may say a file changed or tests passed without proof.

4. **Overly large tool surface area**
   Too many broad tools create unstable behavior.

5. **No summarization strategy**
   Context grows quickly in multi-step coding tasks.

6. **Confusing the Claude Agent SDK with the client SDK**
   The Agent SDK runs Claude Code's own loop and tools. With the client SDK (`anthropic`) you write the loop.

## Verification Checklist

- [ ] Confirm the current official SDK languages in Anthropic docs.
- [ ] Confirm the current package names and install commands.
- [ ] Recheck current tool-use examples and message formatting.
- [ ] Confirm any advanced features or beta surfaces before documenting them.
- [ ] Verify model names rather than hardcoding stale ones.
- [ ] Separate direct SDK guidance from Claude Code guidance.
- [ ] Verify your test-command wrapper and output parsing locally.

## Official Links

- Anthropic docs: https://platform.claude.com/docs/
- Tool use: https://platform.claude.com/docs/en/agents-and-tools/tool-use/overview
- Claude Agent SDK: https://code.claude.com/docs/en/agent-sdk/overview
- Python SDK: https://github.com/anthropics/anthropic-sdk-python
- TypeScript SDK: https://github.com/anthropics/anthropic-sdk-typescript
- MCP docs: https://modelcontextprotocol.io/

## Positioning Summary

Use Claude / Anthropic SDKs when you want to build a **careful custom coding agent** with explicit control over repo inspection, edit decisions, and verification.
