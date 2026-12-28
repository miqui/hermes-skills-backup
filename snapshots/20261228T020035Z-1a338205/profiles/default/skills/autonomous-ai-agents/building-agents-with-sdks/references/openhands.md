# OpenHands Reference

## Overview

OpenHands comes in two forms:

1. **OpenHands Software Agent SDK** (`openhands-sdk` and `openhands-tools` on PyPI) — a Python library with an agent loop, terminal and file-editing tools, workspaces and confirmation policies. You import it in your app.
2. **OpenHands applications** (Agent Canvas, OpenHands Cloud, agent server) — systems built on that SDK that you configure, run and operate.

Compared with the Claude and OpenAI client SDKs, both forms already include the coding-agent loop and tools, and both work with any LiteLLM-supported model.

## Best Fit

Choose OpenHands when:
- You want a ready-made coding-agent runtime.
- You want an agent that can inspect repos, edit files, run commands, and iterate.
- You care more about getting a repo-operating agent working quickly than about building your own orchestration layer from scratch.
- You are comfortable with local/self-hosted/runtime-style setup.

Less ideal when:
- You want only a thin model client and will write the whole loop yourself.
- You need an in-process library in a language other than Python. Other languages use the REST agent server.
- You are building a non-coding agent as the main use case.

## Core Primitives

The useful mental model is:
- **agent**
- **task/session**
- **workspace/runtime/sandbox**
- **model/provider configuration**
- **tool access**
- **repo-aware execution**
- **customization/instructions**

The important thing is that OpenHands already owns much of the agent behavior.

## Best Architecture Pattern

Use OpenHands when you want:
- autonomous software engineering workflows
- an operational agent environment
- faster time to a working coding agent

Do not choose it if your real need is:
- a thin provider SDK
- a highly custom backend control loop

## Minimal Example Sketch

Install both packages in one command. They are released together and must have the same version:

```bash
pip install -U openhands-sdk openhands-tools
export LLM_MODEL=...    # provider-prefixed model id, for example anthropic/<model-id>
export LLM_API_KEY=...
```

```python
import os

from openhands.sdk import LLM, Agent, Conversation, Tool
from openhands.sdk.conversation.state import (
    ConversationExecutionStatus as Status,
    ConversationState,
)
from openhands.sdk.security.confirmation_policy import AlwaysConfirm
from openhands.tools.file_editor import FileEditorTool
from openhands.tools.terminal import TerminalTool

llm = LLM(model=os.environ["LLM_MODEL"], api_key=os.environ["LLM_API_KEY"])
agent = Agent(llm=llm, tools=[Tool(name=TerminalTool.name), Tool(name=FileEditorTool.name)])

conversation = Conversation(agent=agent, workspace=os.getcwd())
conversation.set_confirmation_policy(AlwaysConfirm())
conversation.send_message("Fix the failing API tests with the smallest safe patch.")
conversation.run()

while conversation.state.execution_status == Status.WAITING_FOR_CONFIRMATION:
    for action in ConversationState.get_unmatched_actions(conversation.state.events):
        print(action.tool_name, action.action)
    if input("Run these actions? [y/N] ").strip().lower() != "y":
        conversation.reject_pending_actions("Rejected by the user")
    conversation.run()
```

A local workspace is not a sandbox: the terminal tool runs commands as your user. For unattended runs use `DockerWorkspace` from `openhands-workspace` instead of removing the confirmation policy.

To use OpenHands from TypeScript or another language, run the agent server and call its REST API. See the current docs for the endpoints.

After a run, check the diff and run your own tests or lint outside the agent.

## Concrete Integration Pattern for Domain Workflows

When a user asks to build something "with the OpenHands SDK" for a business workflow such as monitoring prices, checking external data or sending notifications, do not put the business rules in the agent.

Use this pattern instead:

1. Put the durable business logic in a normal app or CLI.
   - configuration parsing
   - provider/API calls
   - normalization
   - rule evaluation
   - notifications
   - persistence or dedupe
2. Use OpenHands as the runtime/operator around that app.
   - run the local scripts or commands
   - inspect outputs such as JSON reports, logs, or diffs
   - summarize results for the user
   - coordinate safe retries or follow-up actions
3. Encode hard constraints in multiple layers.
   - prompt/policy files
   - tool restrictions
   - code-level guardrails
   - credential scoping
4. Prefer a mock or stub provider first when live API credentials or scraping rules are unclear.
   - verify the control flow with deterministic test data
   - add live provider integrations only after checking current official docs

### Example: airfare monitor with "do not buy" policy
For a project that watches ATL -> CDG airfare and emails when the fare falls within a configured range:
- keep price fetching, threshold evaluation, cooldown logic, and email delivery in deterministic Python code
- let OpenHands run the check command, inspect the report, and summarize the result
- do not provide tools or credentials that could log in, enter passenger data, or submit payment
- include explicit policy docs in-repo so OpenHands is operating under reviewable written constraints

## Common Pitfalls

1. **Mixing up the SDK and the applications**
   Decide whether you embed `openhands-sdk` or operate Agent Canvas, Cloud or an agent server.

2. **Underestimating operational setup**
   Runtime, model config, permissions, and sandbox behavior all matter.

3. **Using it for the wrong workload**
   It is strongest for software engineering agents.

4. **Expecting deterministic outcomes without guardrails**
   Like other autonomous agents, it still needs review and boundaries.

5. **Ignoring credential and execution risk**
   Repo access and command execution need careful controls.

## Verification Checklist

- [ ] Check that `openhands-sdk` and `openhands-tools` have the same version.
- [ ] Recheck current install/runtime paths before documenting commands.
- [ ] Confirm current model/provider configuration surfaces.
- [ ] Confirm any GitHub/headless/automation integrations before citing them.
- [ ] Confirm the agent server API before you call it from TypeScript.
- [ ] Confirm that a confirmation policy or a sandboxed workspace is in place.

## Official Links

- Docs: https://docs.openhands.dev/
- SDK docs: https://docs.openhands.dev/sdk
- SDK source: https://github.com/OpenHands/software-agent-sdk
- Applications: https://github.com/OpenHands/OpenHands
- Site: https://www.openhands.dev/

## Positioning Summary

Use OpenHands when you want a coding agent whose loop and tools already exist: embed `openhands-sdk` in a Python app, or operate one of the applications built on it.
