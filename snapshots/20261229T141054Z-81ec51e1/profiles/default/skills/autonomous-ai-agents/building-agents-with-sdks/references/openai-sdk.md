# OpenAI SDK Reference

## Overview

OpenAI is a strong choice when you want a broad official surface for coding-agent development, from low-level model/tool loops up to higher-level agent abstractions.

The practical layers are:

1. **Responses API + official SDKs** — the core low-level foundation for custom coding agents.
2. **Agents SDK** — a higher-level orchestration layer for tool-using and multi-step agents.
3. **Realtime API** — usually secondary for coding agents, but relevant for live pair-programming or voice-assisted development.
4. **Chat Completions** — still supported, relevant mainly for existing systems and OpenAI-compatible backends. The Assistants API was shut down on August 26, 2026; move old code to the Responses API.

For new coding-agent systems, the strongest default is usually **Responses API first**, then move up to the Agents SDK if it reduces boilerplate without taking away necessary control.

## Best Fit

Choose OpenAI when:
- You want a well-supported mainstream SDK path for coding agents.
- You need strong tool use, structured outputs, or higher-level orchestration.
- You want the option to start low-level and later adopt an agent SDK.
- You expect to build bug-fixing, refactoring, or repo-review agents with clear tool boundaries.

Less ideal when:
- You want a ready-made coding-agent runtime rather than a product-embedded SDK.
- You want portability across many model providers more than a direct provider SDK.

## Core Primitives

### Responses API
The key primitives are:
- input
- model
- tools
- structured output / schemas
- response output items
- streaming
- iterative follow-up with tool results

### Agents SDK
Typical abstractions include:
- agent
- runner / run loop
- tools
- handoffs
- guardrails / validation
- tracing / observability
- session/state helpers

### Realtime API
Key concepts include:
- session
- event stream
- text/audio input and output
- tool calls during a live session

## Best Architecture Pattern

If you are building a coding-agent product:
- start with Responses API if you need explicit control
- move to Agents SDK when you want less loop boilerplate
- keep repo access, execution, verification, and policy outside the model abstraction

If you are building a live pair-programming agent:
- add Realtime only if live streaming or voice actually matters
- otherwise keep the first version simpler

## Minimal Example Sketch

These sketches show one request and the tool handlers. They do not include the loop that sends tool results back. The starter templates do, and they also ask a person before a write or a test run.

`run_tests` executes repository code, including code the model just wrote. Run it in a container or VM without credentials.

### Python Responses API coding-agent loop
```python
import subprocess
from pathlib import Path

from openai import OpenAI

client = OpenAI()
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

tools = [{
    "type": "function",
    "name": "read_file",
    "description": "Read a source file from the repo",
    "parameters": {
        "type": "object",
        "properties": {"path": {"type": "string"}},
        "required": ["path"]
    }
}, {
    "type": "function",
    "name": "run_tests",
    "description": "Run targeted tests",
    "parameters": {
        "type": "object",
        "properties": {"scope": {"type": "string"}}
    }
}]

resp = client.responses.create(
    model="gpt-6.2-sol",
    input="Fix the failing serializer tests with the smallest safe patch.",
    tools=tools,
)
```

### TypeScript Responses API coding-agent loop
```ts
import OpenAI from "openai";
import { execFileSync } from "node:child_process";
import { readFileSync, realpathSync } from "node:fs";
import path from "node:path";

const client = new OpenAI({ apiKey: process.env.OPENAI_API_KEY });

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

const resp = await client.responses.create({
  model: "gpt-6.2-sol",
  input: "Investigate the failing login tests and propose the smallest safe fix.",
  tools: [
    {
      type: "function",
      name: "read_file",
      strict: false,
      description: "Read a repo file",
      parameters: {
        type: "object",
        properties: { path: { type: "string" } },
        required: ["path"]
      }
    },
    {
      type: "function",
      name: "run_tests",
      strict: false,
      description: "Run targeted tests",
      parameters: {
        type: "object",
        properties: { scope: { type: "string" } }
      }
    }
  ]
});
```

### Python Agents SDK sketch
```python
# pip install openai-agents
import subprocess
from pathlib import Path

from agents import Agent, Runner, function_tool

ROOT = Path.cwd().resolve()

@function_tool
def read_file(path: str) -> str:
    """Read a source file from the repo."""
    full = (ROOT / path).resolve()
    if not full.is_relative_to(ROOT):
        return "error: path escapes the repo"
    return full.read_text(encoding="utf-8")

@function_tool(needs_approval=True)
def run_tests(scope: str = "") -> str:
    """Run pytest on a test path or node id."""
    if scope.startswith(("-", "@")):
        return "error: scope must be a test path or node id"
    cmd = ["pytest", *([scope] if scope else [])]
    result = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=300)
    return f"exit={result.returncode}\n{result.stdout}\n{result.stderr}"

agent = Agent(
    name="bug-fixer",
    instructions="You are a careful coding agent. Read code, propose minimal edits, and verify them.",
    tools=[read_file, run_tests],
)

result = Runner.run_sync(agent, "Explain why the parser tests fail.", max_turns=12)
while result.interruptions:  # tool calls that wait for a person
    state = result.to_state()
    for item in result.interruptions:
        if input(f"Run {item.name} {item.arguments}? [y/N] ").strip().lower() == "y":
            state.approve(item)
        else:
            state.reject(item)
    result = Runner.run_sync(agent, state, max_turns=12)
print(result.final_output)
```

`Runner.run` is a coroutine; use `await Runner.run(...)` in async code and `Runner.run_sync(...)` otherwise.

### Implementation notes
- Use structured tool contracts and keep command wrappers narrow.
- Separate repo search/read from edit application and from verification.
- Keep the first loop focused on one failure class, not whole-repo autonomy.

## Common Pitfalls

1. **Assuming tool calls execute automatically**
   The application must still execute tools.

2. **Skipping validation**
   Model-generated tool arguments must be checked.

3. **Not bounding the loop**
   Add iteration, time, and retry limits.

4. **Mixing low-level and high-level layers carelessly**
   Choose a clear boundary between Responses API and Agents SDK use.

5. **Using legacy examples as defaults for new systems**
   Old examples can distort the architecture.

6. **Assuming every model supports every feature equally**
   Tool calling, structured outputs, and realtime behavior vary.

## Verification Checklist

- [ ] Confirm the current recommended API surface for new agents.
- [ ] Confirm the current SDK language support.
- [ ] Recheck the current Agents SDK package names and examples.
- [ ] Verify how tool results should be sent back in current docs.
- [ ] Confirm model support for the exact capabilities you need.
- [ ] Recheck Realtime specifics before documenting implementation details.
- [ ] Verify the repo/test command wrappers locally.

## Official Links

- OpenAI docs: https://developers.openai.com/api/docs
- API reference: https://developers.openai.com/api/reference/overview
- Function calling guide: https://developers.openai.com/api/docs/guides/function-calling
- Realtime guide: https://developers.openai.com/api/docs/guides/realtime
- Models and deprecations: https://developers.openai.com/api/docs/models, https://developers.openai.com/api/docs/deprecations
- Agents SDK: https://openai.github.io/openai-agents-python/
- Python SDK: https://github.com/openai/openai-python
- Node SDK: https://github.com/openai/openai-node

## Positioning Summary

Use OpenAI SDKs when you want a **broad official coding-agent surface** with a path from low-level control to higher-level orchestration.
