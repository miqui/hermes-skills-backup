/* Minimal TypeScript coding-agent starter.
 *
 * What this shows:
 * - narrow repo tools with validated arguments
 * - a bounded tool-dispatch loop
 * - human approval before a write or a test run
 * - targeted test execution with a timeout
 * - structured tool results
 *
 * This is a starter template, not a production-ready agent. Running tests
 * executes code from the repository, including code the model just wrote. Run
 * the agent in a container or VM without credentials, and keep the approvals.
 *
 * Recheck SDK methods and model names against current docs.
 */

import OpenAI from "openai";
import { execFileSync } from "node:child_process";
import { existsSync, lstatSync, readFileSync, realpathSync, writeFileSync } from "node:fs";
import path from "node:path";
import { createInterface } from "node:readline/promises";

const MODEL = process.env.OPENAI_MODEL ?? "gpt-6.2-sol";
const REPO_ROOT = realpathSync(process.cwd());
const MAX_TURNS = 12;
const TEST_TIMEOUT_MS = 300_000;
const MAX_OUTPUT_CHARS = 20_000;

type ToolResult = { ok: boolean; error?: string; [key: string]: unknown };

const TOOLS: OpenAI.Responses.FunctionTool[] = [
  {
    type: "function",
    name: "read_file",
    description: "Read a UTF-8 text file from the repository.",
    strict: true,
    parameters: {
      type: "object",
      properties: { path: { type: "string" } },
      required: ["path"],
      additionalProperties: false,
    },
  },
  {
    type: "function",
    name: "run_tests",
    description: "Run pytest. Scope is a test path or node id; null runs everything.",
    strict: true,
    parameters: {
      type: "object",
      properties: { scope: { type: ["string", "null"] } },
      required: ["scope"],
      additionalProperties: false,
    },
  },
  {
    type: "function",
    name: "write_file",
    description: "Replace the whole content of one repository file.",
    strict: true,
    parameters: {
      type: "object",
      properties: { path: { type: "string" }, new_content: { type: "string" } },
      required: ["path", "new_content"],
      additionalProperties: false,
    },
  },
];

function requireString(value: unknown, name: string): string {
  if (typeof value !== "string") throw new Error(`${name} must be a string`);
  return value;
}

/** Resolve symlinks and refuse anything outside the repo or inside .git. */
function safePath(relativePath: string): string {
  let full = path.resolve(REPO_ROOT, relativePath);
  if (!existsSync(full) && lstatSync(full, { throwIfNoEntry: false })?.isSymbolicLink()) {
    throw new Error(`broken symlink: ${relativePath}`);
  }
  // A new file has no real path yet, so resolve its parent directory instead.
  full = existsSync(full)
    ? realpathSync(full)
    : path.join(realpathSync(path.dirname(full)), path.basename(full));
  const relative = path.relative(REPO_ROOT, full);
  const parts = relative.split(path.sep);
  if (parts[0] === ".." || path.isAbsolute(relative)) {
    throw new Error(`path escapes repo root: ${relativePath}`);
  }
  if (parts.some((part) => part.toLowerCase() === ".git")) throw new Error(".git is off limits");
  return full;
}

/** Ask a person. Without a terminal the answer is no. */
async function approve(action: string, detail: string): Promise<boolean> {
  if (!process.stdin.isTTY) return false;
  console.log(`\n--- ${action} ---\n${detail}\n`);
  const prompt = createInterface({ input: process.stdin, output: process.stdout });
  try {
    return (await prompt.question("Allow this? [y/N] ")).trim().toLowerCase() === "y";
  } finally {
    prompt.close();
  }
}

function readFileTool(filePath: string): ToolResult {
  return { ok: true, path: filePath, content: readFileSync(safePath(filePath), "utf8") };
}

async function runTestsTool(scope: string | null): Promise<ToolResult> {
  // A leading "-" would be read as a pytest option, "@" as an argument file.
  if (scope && /^[-@]/.test(scope)) return { ok: false, error: "scope must be a test path or node id" };
  const args = scope ? [scope] : [];
  const command = ["pytest", ...args];
  if (!(await approve("run tests", command.join(" ")))) {
    return { ok: false, error: "test run was not approved" };
  }
  try {
    const stdout = execFileSync("pytest", args, {
      cwd: REPO_ROOT,
      encoding: "utf8",
      stdio: ["ignore", "pipe", "pipe"],
      timeout: TEST_TIMEOUT_MS,
      maxBuffer: 50 * 1024 * 1024,
    });
    return { ok: true, command, exit_code: 0, stdout: stdout.slice(-MAX_OUTPUT_CHARS), stderr: "" };
  } catch (error: any) {
    // No exit status means pytest did not start, timed out or was killed.
    if (typeof error.status !== "number") return { ok: false, command, error: String(error.message) };
    return {
      ok: true,
      command,
      exit_code: error.status,
      stdout: String(error.stdout ?? "").slice(-MAX_OUTPUT_CHARS),
      stderr: String(error.stderr ?? "").slice(-MAX_OUTPUT_CHARS),
    };
  }
}

async function writeFileTool(filePath: string, newContent: string): Promise<ToolResult> {
  const full = safePath(filePath);
  if (!(await approve(`write ${filePath}`, newContent))) {
    return { ok: false, error: "write was not approved", path: filePath };
  }
  writeFileSync(full, newContent, "utf8");
  return { ok: true, path: filePath, bytes_written: Buffer.byteLength(newContent, "utf8") };
}

async function dispatchTool(name: string, rawArguments: string): Promise<ToolResult> {
  try {
    const args = JSON.parse(rawArguments) as Record<string, unknown>;
    if (name === "read_file") return readFileTool(requireString(args.path, "path"));
    if (name === "run_tests") {
      return await runTestsTool(args.scope == null ? null : requireString(args.scope, "scope"));
    }
    if (name === "write_file") {
      return await writeFileTool(
        requireString(args.path, "path"),
        requireString(args.new_content, "new_content"),
      );
    }
    return { ok: false, error: `unknown tool: ${name}` };
  } catch (error) {
    return { ok: false, error: String(error) };
  }
}

/** Loop until the model stops calling tools or the turn limit is reached. */
async function runAgent(client: OpenAI, task: string): Promise<string> {
  const conversation: OpenAI.Responses.ResponseInput = [{ role: "user", content: task }];
  for (let turn = 0; turn < MAX_TURNS; turn++) {
    const response = await client.responses.create({ model: MODEL, input: conversation, tools: TOOLS });
    conversation.push(...(response.output as OpenAI.Responses.ResponseInputItem[]));
    let called = false;
    for (const item of response.output) {
      if (item.type !== "function_call") continue;
      called = true;
      conversation.push({
        type: "function_call_output",
        call_id: item.call_id,
        output: JSON.stringify(await dispatchTool(item.name, item.arguments)),
      });
    }
    if (!called) return response.output_text;
  }
  throw new Error(`stopped after ${MAX_TURNS} turns without a final answer`);
}

async function main(): Promise<void> {
  const task =
    "Fix the failing parser tests with the smallest safe patch. " +
    "Read relevant files first, then run targeted tests.";
  console.log(await runAgent(new OpenAI(), task));
  console.log("\nReview `git diff` and run the tests yourself before you accept the change.");
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
