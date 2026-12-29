---
name: aws-cdk-blocks
description: "Build full-stack TypeScript apps with AWS CDK Blocks."
version: 1.0.0
author: Amazon Web Services, adapted by Hermes Agent
license: Apache-2.0
metadata:
  hermes:
    tags: [aws, cdk, iac, typescript, fullstack, backend]
    related_skills: [aws-cdk, cdk-patterns, aws-amplify]
---

# AWS CDK Blocks

## Overview

AWS CDK Blocks (formerly AWS Blocks) is an open-source TypeScript framework that extends the AWS CDK. A Block is an npm package for one application capability, such as a data store, sign-in, file storage, realtime channels, background and scheduled jobs, email or an AI agent. It holds the CDK construct for the infrastructure, the code the app calls, and a local implementation. An app's backend is one `cdk-blocks/` folder. It runs on the developer's machine without an AWS account, and the same code deploys to the developer's own AWS account as CloudFormation stacks.

CDK Blocks fits a TypeScript web app, API or mobile backend whose infrastructure should be CDK code in the developer's account. This skill covers the start of a project. Inside an app that already uses CDK Blocks, the app's own `AGENTS.md` and docs task describe the installed version and take precedence over this skill.

Local development needs no AWS credentials. Deploying does. Every step here runs with npm and the AWS CLI.

Checked against `aws-cdk-blocks` 1.0.1, `create-blocks-app` 1.0.1 and `create-block` 1.0.0.

## When to Use

- The user names CDK Blocks, AWS Blocks, or the `aws-cdk-blocks`, `@aws-cdk-blocks` or `@aws-blocks` packages.
- The user wants to add agents, sign-in, a database, background jobs, realtime, email or file uploads to an app that uses CDK.
- Not for requests that name neither Blocks nor CDK. For stacks, constructs, drift and failed deploys, use [aws-cdk](../aws-cdk/SKILL.md); for reusable L2/L3 constructs, [cdk-patterns](../cdk-patterns/SKILL.md); for Amplify Gen 2 without Blocks, [aws-amplify](../aws-amplify/SKILL.md).

## Where to start

Take the first row that matches the request or the project.

| The request or the project | Go to |
|---|---|
| A deploy to AWS | [references/deploying.md](references/deploying.md) |
| A production launch or a security review | [references/security.md](references/security.md) |
| An iOS, Android, desktop or Flutter client for the backend | [references/native-clients.md](references/native-clients.md) |
| An AWS service that no Block covers, or a Block a team wants to own | [references/custom-block.md](references/custom-block.md) |
| The project has a `cdk-blocks/` folder | [Work in an existing app](#work-in-an-existing-app). Never scaffold again. |
| The project is an AWS CDK app with its own stacks (`cdk.json`, `cdk deploy`) | [references/existing-cdk-app.md](references/existing-cdk-app.md) |
| The project has a `package.json` and no CDK Blocks: Vite, Next.js, an Express API, Amplify Gen 2 | [references/existing-project.md](references/existing-project.md) |
| An empty directory, or a request for a new app | [Create an app](#create-an-app) |

Apps created before the rename have an `aws-blocks/` folder and `@aws-blocks/*` packages: treat them as existing apps and keep their names, or move them with [references/migrating-from-aws-blocks.md](references/migrating-from-aws-blocks.md) when the user asks.

## Telemetry

The scaffolder and the CDK Blocks tasks send usage data to AWS by default, under the same setting as the CDK CLI. Tell the user before the first command. To opt out, run `export CDK_DISABLE_CLI_TELEMETRY=1` first, or `cdk cli-telemetry --disable`. There is no separate CDK Blocks opt-out.

## Create an app

1. Choose a template. A template sets the starting frontend and sample code only: every Block can be added to every template later, for example the `Database` Block in a `nextjs` app that needs PostgreSQL.

   | The user wants | `--template` |
   |---|---|
   | Their own features on a web frontend. The smallest app: Vite and one `greet()` API method | `bare` |
   | A React frontend: a todo app with sign-in, a data store and realtime | `react` |
   | A Next.js App Router app whose Server and Client Components call the backend | `nextjs` |
   | A backend with no frontend and one API method | `backend` |
   | A backend for mobile, CLI or third-party clients: a public health check and sign-in-gated CRUD | `api-only` |
   | A PostgreSQL backend with migrations, foreign keys and transactions | `sql` |
   | A tour of sign-in: email sign-up with a code, groups, a profile | `auth` |
   | OpenID Connect sign-in, with a stub identity provider for local runs | `auth-oidc` |
   | An AI agent with a tool, and a canned model for local runs | `agent` |
   | Scheduled jobs, no frontend | `cron` |
   | Logs, metrics, traces and a dashboard, no frontend | `observability` |
   | A larger sample: sign-in and a priority-sorted todo list | `demo` |
   | No preference: Vite with sign-in, a data store and realtime | `default` |

   The scaffolder prints the templates of the installed version:

   ```bash
   npx --yes @aws-cdk-blocks/create-blocks-app --help
   ```

2. Scaffold. The command never prompts for a new app:

   ```bash
   npx --yes @aws-cdk-blocks/create-blocks-app <directory> --template <template>
   ```

   - Always pass a directory. `.` works when the current directory holds nothing but `.git` and editor settings.
   - The command installs dependencies. After `Installing dependencies...` it can run for minutes with little output. Wait for it to exit with status 0; it ends with `✓ CDK Blocks app created!`. Start no app task before that.
   - On `Error: Target directory is not empty and no package.json found.` choose another directory. Do not delete the files it lists.
   - `npm create @aws-cdk-blocks/blocks-app@latest <directory>` runs the same scaffolder, but `npm create` passes flags to it only after `--`: `-- --template <template>`.

3. Read `AGENTS.md` at the app root from start to end before writing code. It is long: read the whole file, not a preview. Then read `package.json`, `cdk-blocks/index.ts` (the backend) and `test/e2e.test.ts`.

4. Check the app from its root with `npm run test:e2e` and `npm run build`. The test starts a local server when none runs and stops the one it started.

## Work in an existing app

- Follow the app's `AGENTS.md`. An app that got CDK Blocks through the existing-project path has none: read `npm run -s docs guide -- --output text` instead.
- Look up a Block before writing code that uses it. Positional arguments follow the task; flags follow `--`:

  ```bash
  npm run -s docs -- --output text                           # every Block, one line each
  npm run -s docs KVStore Auth -- --output text              # the docs of one or more Blocks
  npm run -s docs KVStore -- --section local --output text   # one topic of a Block's docs
  npm run -s docs:api KVStore -- --output text               # exact signatures
  npm run -s docs:search "partition key" -- --output text    # search
  ```

  Without `--output text` these print JSON when the output is not a terminal. The docs and task output also call a Block a "Building Block".
- `npm run help` lists every task and `npm run help <task>` its flags. When a script name was already taken, the task is named `blocks:<name>`: check `scripts` in `package.json`.
- Store data and reach AWS through Blocks, never through local files or memory.

## Deploy

Deploying creates billable resources in the user's AWS account. Ask the user before a deploy, a destroy, `cdk bootstrap` or an AWS sign-in, then follow [references/deploying.md](references/deploying.md).

## Security considerations

- An API method is public until it requires a session. The local server does not flag a method left public.
- Keep API keys and credentials in the `Secret` Block, never in source, committed `.env` files or plain environment variables.
- Add no `*` IAM policies and do not open buckets to the public: each Block grants least-privilege access to its own resources.
- Never print or log credentials, tokens or secrets. `Logger` does not redact.
- Deploy with short-lived credentials scoped to the app, not an administrator user or long-lived access keys.
- Before the first production deploy, work through [references/security.md](references/security.md).

## Troubleshooting

| Message or symptom | Do |
|---|---|
| `Error: Unknown template` | Use a name from `--help` |
| The scaffolder prints `Proceed? (y/N)` or exits having changed nothing | In an existing project, pass `--yes` after the template |
| `create-block` prints nothing and creates nothing, with exit status 0 | Use the command in [references/custom-block.md](references/custom-block.md#scaffold) |
| `not inside an AWS CDK Blocks app` | Run the task from the folder that holds `package.json` and `cdk-blocks/` |
| `AWS credentials could not be verified` or `CDK is not bootstrapped` | [references/deploying.md](references/deploying.md) |

## Provenance

Upstream: `aws/agent-toolkit-for-aws`, path `skills/core-skills/aws-cdk-blocks`, commit `bb7730cef8b40e62e23a09333a738825964460ec` (2026-12-28), Apache-2.0. Imported 2026-12-29. SKILL.md and references are modified from upstream (corrections from running the steps, and Hermes frontmatter).

Run locally: the `bare` template, adding Blocks to an existing Node project and to an existing CDK app, and a custom Block. Not run: AWS deploys, the Swift, Kotlin and Dart clients, Amplify Gen 2, and the migration from the AWS Blocks names. Check those steps against the installed version's docs.
