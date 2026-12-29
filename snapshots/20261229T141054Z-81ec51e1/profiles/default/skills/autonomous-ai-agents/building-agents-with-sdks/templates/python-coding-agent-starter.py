"""Minimal Python coding-agent starter.

What this shows:
- narrow repo tools with validated arguments
- a bounded tool-dispatch loop
- human approval before a write or a test run
- targeted test execution with a timeout
- structured tool results

This is a starter template, not a production-ready agent. Running tests executes
code from the repository, including code the model just wrote. Run the agent in a
container or VM without credentials, and keep the approval prompts.

Recheck provider SDK methods and model names against current docs.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from openai import OpenAI
from openai.types.responses import ToolParam

MODEL = os.environ.get("OPENAI_MODEL", "gpt-6.2-sol")
REPO_ROOT = Path.cwd().resolve()
MAX_TURNS = 12
TEST_TIMEOUT_SECONDS = 300
MAX_OUTPUT_CHARS = 20_000

TOOLS: list[ToolParam] = [
    {
        "type": "function",
        "name": "read_file",
        "description": "Read a UTF-8 text file from the repository.",
        "strict": True,
        "parameters": {
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "required": ["path"],
            "additionalProperties": False,
        },
    },
    {
        "type": "function",
        "name": "run_tests",
        "description": "Run pytest. Scope is a test path or node id; null runs everything.",
        "strict": True,
        "parameters": {
            "type": "object",
            "properties": {"scope": {"type": ["string", "null"]}},
            "required": ["scope"],
            "additionalProperties": False,
        },
    },
    {
        "type": "function",
        "name": "write_file",
        "description": "Replace the whole content of one repository file.",
        "strict": True,
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "new_content": {"type": "string"},
            },
            "required": ["path", "new_content"],
            "additionalProperties": False,
        },
    },
]


def _ok(data: dict[str, Any]) -> str:
    return json.dumps({"ok": True, **data})


def _err(message: str, **extra: Any) -> str:
    return json.dumps({"ok": False, "error": message, **extra})


def safe_path(path: str) -> Path:
    """Resolve symlinks and refuse anything outside the repo or inside .git."""
    full = (REPO_ROOT / path).resolve()
    if not full.is_relative_to(REPO_ROOT):
        raise ValueError("path escapes repo root")
    if any(part.lower() == ".git" for part in full.relative_to(REPO_ROOT).parts):
        raise ValueError(".git is off limits")
    return full


def approve(action: str, detail: str) -> bool:
    """Ask a person. Without a terminal the answer is no."""
    if not sys.stdin.isatty():
        return False
    print(f"\n--- {action} ---\n{detail}\n")
    return input("Allow this? [y/N] ").strip().lower() == "y"


def read_file(path: str) -> str:
    full = safe_path(path)
    if not full.is_file():
        return _err("file not found", path=path)
    return _ok({"path": path, "content": full.read_text(encoding="utf-8")})


def run_tests(scope: str | None = None) -> str:
    # A leading "-" would be read as a pytest option, "@" as an argument file.
    if scope and scope.startswith(("-", "@")):
        return _err("scope must be a test path or node id", scope=scope)
    cmd = ["pytest", *([scope] if scope else [])]
    if not approve("run tests", " ".join(cmd)):
        return _err("test run was not approved")
    try:
        result = subprocess.run(
            cmd, cwd=REPO_ROOT, capture_output=True, text=True, timeout=TEST_TIMEOUT_SECONDS
        )
    except subprocess.TimeoutExpired:
        return _err("tests timed out", timeout_seconds=TEST_TIMEOUT_SECONDS)
    return _ok(
        {
            "command": cmd,
            "exit_code": result.returncode,
            "stdout": result.stdout[-MAX_OUTPUT_CHARS:],
            "stderr": result.stderr[-MAX_OUTPUT_CHARS:],
        }
    )


def write_file(path: str, new_content: str) -> str:
    full = safe_path(path)
    if not approve(f"write {path}", new_content):
        return _err("write was not approved", path=path)
    full.write_text(new_content, encoding="utf-8")
    return _ok({"path": path, "bytes_written": len(new_content.encode("utf-8"))})


HANDLERS: dict[str, Callable[..., str]] = {
    "read_file": read_file,
    "run_tests": run_tests,
    "write_file": write_file,
}


def dispatch_tool(name: str, raw_arguments: str) -> str:
    handler = HANDLERS.get(name)
    if handler is None:
        return _err("unknown tool", tool=name)
    try:
        return handler(**json.loads(raw_arguments))
    except (OSError, TypeError, ValueError) as exc:  # includes bad JSON and bad encodings
        return _err(str(exc), tool=name)


def run_agent(client: OpenAI, task: str) -> str:
    """Loop until the model stops calling tools or the turn limit is reached."""
    conversation: list[Any] = [{"role": "user", "content": task}]
    for _ in range(MAX_TURNS):
        response = client.responses.create(model=MODEL, input=conversation, tools=TOOLS)
        conversation += response.output
        calls = [item for item in response.output if item.type == "function_call"]
        if not calls:
            return response.output_text
        for call in calls:
            conversation.append(
                {
                    "type": "function_call_output",
                    "call_id": call.call_id,
                    "output": dispatch_tool(call.name, call.arguments),
                }
            )
    raise RuntimeError(f"stopped after {MAX_TURNS} turns without a final answer")


def main() -> None:
    task = (
        "Fix the failing parser tests with the smallest safe patch. "
        "Read relevant files first, then run targeted tests."
    )
    print(run_agent(OpenAI(), task))
    print("\nReview `git diff` and run the tests yourself before you accept the change.")


if __name__ == "__main__":
    main()
