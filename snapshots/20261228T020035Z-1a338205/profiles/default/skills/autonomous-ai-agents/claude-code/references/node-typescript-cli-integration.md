# Node/TypeScript Claude Code Integration

Use this reference when a Node or TypeScript application needs to invoke Claude Code as part of an app workflow rather than as a human-run terminal session.

## Key Finding

The npm package `@anthropic-ai/claude-code` is the CLI: it declares a `claude` binary and no importable entry point, so `query()` cannot be imported from it.

The importable API is a separate package, `@anthropic-ai/claude-agent-sdk` (Node.js 18.14 or later):

```typescript
import { query } from "@anthropic-ai/claude-agent-sdk";

for await (const message of query({
  prompt: "Summarize this repository",
  options: { allowedTools: ["Read"], maxTurns: 5 },
})) {
  if (message.type === "result" && message.subtype === "success") {
    console.log(message.result);
  }
}
```

Use the SDK for new app code. Use the CLI pattern below when the app can only rely on an installed `claude` binary.

## Safe Integration Pattern

Without the SDK, invoke Claude through a small typed helper around `child_process.spawn`. Pass the prompt as an argument array element or on stdin, never through a shell string.

Recommended command pattern:

```bash
claude -p --output-format json <prompt>
```

Common app-friendly variant:

```bash
<command> <args...> -p --output-format json <prompt>
```

Examples:

```bash
npx claude -p --output-format json "Write a 2-sentence BTC price alert as JSON"
claude -p --output-format json "Summarize this diff"
```

## What to Parse

For `--output-format json`, parse the final JSON object and read the `result` field. Treat a non-zero exit, a `subtype` other than `success`, `is_error: true`, or a missing/empty `result` as failure.

Typical shape:

```json
{
  "type": "result",
  "subtype": "success",
  "is_error": false,
  "result": "...",
  "session_id": "..."
}
```

## App Integration Guidance

- Keep Claude invocation behind an adapter such as `query(options)`.
- Make the command and args env-configurable for portability, e.g. `CLAUDE_COMMAND`, `CLAUDE_ARGS`.
- Add a timeout and kill the subprocess on expiry.
- Capture both stdout and stderr; include stderr in failure messages.
- Validate the Claude response before using it in downstream actions like email sending.
- Provide a deterministic fallback path if Claude is unavailable, unauthenticated, times out, or returns malformed output.

## Good Fit

This pattern is appropriate when Claude is one step inside a larger workflow, for example:
- composing an email body
- summarizing an API response
- generating a short notification
- classifying or extracting structured text

## Notable Pitfall

If the user asks for a TypeScript app using the Claude Agent SDK, install `@anthropic-ai/claude-agent-sdk`. An `import { query }` from `@anthropic-ai/claude-code` fails.
