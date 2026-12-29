---
name: cicd-automation-workflow-automate
description: Build GitHub Actions workflows to test, release, and deploy.
version: 2.0.0
author: Community, revised by Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [ci-cd, github-actions, automation, workflows, pipelines]
    related_skills: [deployment-pipeline-design, github-actions-ci, github-actions-workflow-security-review, terraform-infrastructure]
---

# CI/CD Automation Skill

Replaces manual build, test, release and deploy steps with GitHub Actions workflows. Starts from linted templates and adapts them to the repository. It does not choose a rollout strategy (see `deployment-pipeline-design`) or audit existing workflows (see `github-actions-workflow-security-review`).

## When to Use

- Setting up CI/CD, release, docs, Terraform or security-scan workflows
- Replacing a manual or scripted deployment
- Updating workflows that use retired actions or long-lived cloud keys

Don't use for a one-off command or for a CI system other than GitHub Actions.

## Prerequisites

- `gh` signed in, and `actionlint` for checking workflows
- For AWS deploys: a GitHub OIDC provider and IAM roles in the account
- For production: a GitHub environment with required reviewers

## How to Run

Copy the closest template into `.github/workflows/`, adapt it, then run `actionlint` through the `terminal` tool.

## Quick Reference

| Need | Template |
|---|---|
| Test, build, scan, deploy to staging then production | `templates/ci-cd.yml` with `templates/deploy-ecs.yml` |
| Version, changelog and npm publish | `templates/release.yml` |
| Terraform plan on PR, apply on main | `templates/terraform.yml` |
| Dependency, misconfiguration, secret and code scans | `templates/security.yml` |
| Documentation on GitHub Pages | `templates/docs-pages.yml` |

`references/implementation-playbook.md` covers OIDC trust policies, action pinning, Renovate, pre-commit and migration from older workflows.

## Procedure

1. Read the existing workflows, build scripts and package scripts. List what is still done by hand.
2. Pick the templates that fit. Replace the script names, `vars.*` values and paths with the project's own.
3. Check that each referenced npm script, path and variable exists.
4. Set `permissions: contents: read` at the top, and grant more only in the job that needs it.
5. Pin third-party actions to a full commit SHA, with the version in a comment.
6. Create the environments and their reviewers before merging a deploy workflow. **Ask the user before running or enabling anything that deploys, publishes or applies.**
7. Run `actionlint`, open a PR, and confirm the checks pass.

Report the pipeline stages and triggers, the files added, the secrets and variables the user must create, and how to roll back.

## Pitfalls

- **Matrix jobs run in parallel.** A `[staging, production]` matrix deploys both at once. Use separate jobs joined by `needs`.
- **`cmd | tee` hides failures.** The default shell has no `pipefail`. Set `shell: bash` explicitly.
- **`export` lasts for one step.** Write to `$GITHUB_ENV` to share a value between steps.
- **`${{ }}` inside `run:` is a script-injection risk** for branch names, titles and other user input. Pass it through `env:`.
- **`@master` and version tags can be moved.** Trivy's action was hijacked this way in March 2026 (GHSA-69fq-xp46-6x23).
- **An `environment:` gates nothing** until it has required reviewers.
- **`actions/upload-artifact@v3` and `actions/cache@v3`** no longer run.

## Verification

```bash
actionlint .github/workflows/*.yml
```
