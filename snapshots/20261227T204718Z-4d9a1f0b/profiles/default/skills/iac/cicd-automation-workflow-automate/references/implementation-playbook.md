# CI/CD Implementation Playbook

Background for the workflows in `templates/`. Versions were checked in December 2026.

## Pinning actions

Actions from `actions/*` use a major tag. Every other action is pinned to a full commit SHA, because a tag can be moved to point at malicious code. To look one up:

```bash
gh api repos/OWNER/REPO/commits/v1.2.3 --jq .sha
```

Keep the version in a trailing comment (`# v1.2.3`). Renovate and Dependabot then update both.

## AWS access without stored keys

Use GitHub's OIDC provider instead of `AWS_ACCESS_KEY_ID` secrets. The role's trust policy decides which workflows can assume it, so scope `sub` tightly:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::111122223333:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
          "token.actions.githubusercontent.com:sub": "repo:my-org/my-repo:environment:production"
        }
      }
    }
  ]
}
```

The `sub` value depends on how the job runs:

| Job | `sub` |
|---|---|
| Uses `environment: production` | `repo:ORG/REPO:environment:production` |
| Push to main, no environment | `repo:ORG/REPO:ref:refs/heads/main` |
| Pull request | `repo:ORG/REPO:pull_request` |

Repositories created, renamed or transferred after July 15, 2026 use an immutable format that includes IDs, for example `repo:my-org@123456/my-repo@456789:environment:production`. Use the format that matches the repository, or role assumption fails.

Use separate roles for build, staging, production, Terraform plan (read-only) and Terraform apply. Never use `repo:ORG/*`.

## Build once, deploy the same image

`ci-cd.yml` builds one image, scans it, and passes its digest to each deploy. Don't rebuild per environment: production would run an image that staging never tested. Put environment differences in the ECS task definition.

To roll back, deploy the previous task definition revision:

```bash
aws ecs update-service --cluster CLUSTER --service SERVICE --task-definition FAMILY:PREVIOUS_REVISION
```

Also turn on the ECS deployment circuit breaker with rollback, so a failed deploy reverts by itself.

## Release configuration

`release.yml` reads `.releaserc.json`:

```json
{
  "branches": ["main", { "name": "beta", "prerelease": true }],
  "plugins": [
    "@semantic-release/commit-analyzer",
    "@semantic-release/release-notes-generator",
    "@semantic-release/npm",
    "@semantic-release/github"
  ]
}
```

This keeps the changelog in GitHub Releases. Committing `CHANGELOG.md` back needs `@semantic-release/git` and a token that can push to a protected branch, so add it only if the project needs the file.

## Terraform

- State locking: set `use_lockfile = true` in the S3 backend. DynamoDB locking is deprecated.
- Plans can contain secrets, and job summaries on public repositories are public. Leave out the summary step if that applies.
- Apply only from main, behind an environment with reviewers.

## Dependency updates with Renovate

```json
{
  "$schema": "https://docs.renovatebot.com/renovate-schema.json",
  "extends": ["config:recommended", "helpers:pinGitHubActionDigests"],
  "timezone": "America/New_York",
  "schedule": ["before 5am every weekday", "every weekend"],
  "minimumReleaseAge": "7 days",
  "vulnerabilityAlerts": { "labels": ["security"], "minimumReleaseAge": null },
  "packageRules": [
    {
      "description": "Merge low-risk dev dependency updates once tests pass",
      "matchDepTypes": ["devDependencies"],
      "matchUpdateTypes": ["minor", "patch"],
      "automerge": true
    },
    { "matchPackageNames": ["/^eslint/"], "groupName": "eslint" }
  ]
}
```

`minimumReleaseAge` delays updates so a compromised release can be caught first. Keep production dependencies out of `automerge`.

## Pre-commit hooks

```yaml
# .pre-commit-config.yaml (run `pre-commit autoupdate` to refresh the versions)
repos:
  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v6.0.0
    hooks:
      - id: trailing-whitespace
      - id: end-of-file-fixer
      - id: check-yaml
      - id: check-merge-conflict
      - id: detect-private-key
  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: v0.17.8
    hooks:
      - id: ruff-check
        args: [--fix]
      - id: ruff-format
  - repo: local
    hooks:
      - id: eslint
        name: eslint
        entry: npx eslint --fix
        language: system
        files: \.[cm]?[jt]sx?$
```

Run tests in CI or on `pre-push`, not on every commit.

## Migrating older workflows

| Old | Now |
|---|---|
| `actions/cache@v3`, `upload-artifact@v3` | Current major; v3 no longer runs |
| `node-version` 16, 18 or 20 | 22 or 24; the others are past end of life |
| `returntocorp/semgrep-action` | `semgrep scan` in the `semgrep/semgrep` image |
| `SonarSource/sonarcloud-github-action` | `SonarSource/sonarqube-scan-action` |
| `8398a7/action-slack` | `slackapi/slack-github-action` |
| `npm audit --production` | `npm audit --omit=dev` |
| `docker-compose` | `docker compose` |
| pre-commit `stages: [commit]` | `stages: [pre-commit]` |
| Renovate `config:base`, `matchPackagePatterns` | `config:recommended`, `matchPackageNames` with `/regex/` |
| `AWS_ACCESS_KEY_ID` secrets | OIDC with `role-to-assume` |
