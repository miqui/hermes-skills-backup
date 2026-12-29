---
name: corpus-change-governance
description: "Use before mutating any Hermes skill corpus file."
version: 1.1.0
author: Hermes Agent
license: MIT
tags: [corpus, governance, workflow, skills, git, pull-requests, approval-gates]
---

# Corpus Change Governance

**Hard gate workflow for ANY mutation of the Hermes skill corpus** (`~/.hermes/skills/`).
This skill MUST be loaded and followed before writing, patching, or deleting any
SKILL.md, DESCRIPTION.md, or supporting file in the corpus.

## Trigger

Any task that will modify, add, or remove files under `~/.hermes/skills/` — including
but not limited to: adding tags, fixing frontmatter, renaming skills, adding new
skills, reorganizing categories, deleting skills, or updating skill bodies.

This does NOT apply to read-only operations: scanning, searching, listing, or
viewing skills.

## The 7 Gates

### Gate 1: Read-only scan and plan

Analyze the corpus to identify every file that needs to change. Produce a concrete
plan:

- List each affected file path
- Describe the exact change (what lines, what old → new)
- Explain why the change is needed
- Note any risks (YAML structure, cross-references, category implications)

**Do NOT write anything yet.** This is reconnaissance only.

### Gate 2: Present plan and wait for approval

Present the full change plan to the user. Ask for explicit approval before
proceeding. Use the `clarify` tool if needed.

**Never skip this gate.** Even if the change seems mechanical or small —
corpus YAML edits always require approval. The user's profile says: *"never
edit live corpus/YAML without approval."*

### Gate 3: Clean worktree from origin/main

On approval, create a fresh git worktree branched from `origin/main` of
`hermes-skills-backup`:

```bash
cd /Users/miqui/development/hermes-skills-backup
git fetch origin
git worktree add ../hsb-worktree-<branch-name> -b <branch-name> origin/main
```

**Never work in the primary checkout.** The user's profile says: *"always start
from a fresh git worktree on `origin/main`, not the primary checkout."*

The skills are in `profiles/default/skills/`. Edit the files there. `snapshots/` holds
older snapshots and is frozen; CI fails any PR that changes it.

### Gate 4: Edit in the worktree

Make all edits to `profiles/` in the worktree — never to the live
`~/.hermes/skills/` directory directly.

- Use `patch` or `write_file` on the worktree copies
- Validate YAML frontmatter after every edit (parse with PyYAML)
- Do not create a snapshot. CI tags the merge commit, and that tag is the snapshot

### Gate 5: Validate the skills

Run the backup validation suite:

```bash
cd ../hsb-worktree-<branch-name>
/Users/miqui/development/hermes-skills-backup/.venv/bin/hsb-validate --working-tree
git add -A profiles && git diff --cached --stat origin/main   # staging makes new files show up
```

The diff must list only the skills in the approved plan.

Validation must return `OK` (0 errors). Warnings from pre-existing secret-detection
false positives on documentation/example files are acceptable — confirm they are
not from your changes.

### Gate 6: Push and open PR via git-workflow.sh

Commit the changes, then push and create the PR using the wrapper script —
**never raw git push**:

```bash
/Users/miqui/development/scripts/git-workflow.sh
```

The user's memory says: *"repository creation, pushing commits, and creating
pull requests must always and only use `/Users/miqui/development/scripts/git-workflow.sh`.
If that script fails, do not attempt workarounds; only report the problem."*

**The PR must be opened BEFORE the push lands.** The workflow is:
1. Commit locally in the worktree
2. Use `git-workflow.sh` to push the branch and open the PR
3. Report the PR URL to the user

**Never push directly to `main`.** Never push a branch without an associated PR.
The user's memory says: *"a snapshot commit must ALWAYS be delivered through a
GitHub pull request — never pushed directly to main or merged without a PR."*

### Gate 7: Sync to live corpus after merge

Only after the PR is reviewed and merged:
1. Pull `origin/main` in the primary checkout, then run `git fetch --tags`. The Tag
   Snapshot workflow creates the new tag shortly after the merge
2. Copy each changed skill to the live corpus:
   `mkdir -p ~/.hermes/skills/<skill> && rsync -a --delete profiles/default/skills/<skill>/ ~/.hermes/skills/<skill>/`,
   where `<skill>` includes the category, such as `iac/cloud/aws/aws-cdk`.
   If the PR removed a skill, ask before removing the live copy
3. Verify each one with `diff -r`

`hsb-restore --snapshot-id <tag> --target-hermes-home ~/.hermes --apply` syncs
everything at once, but it **replaces the whole `~/.hermes/skills/` folder**. Archived
skills in `.archive/`, `.hub/` and any local-only skills are deleted. Do a dry run, and
get the user's approval first.

**Do not sync before merge.** The live corpus should only reflect approved,
merged changes.

## Working on several skills (learned procedure)

1. Before editing, compare the target skills with the live corpus (`diff -rq`). If they differ, ask which version to keep, so the PR carries no unrelated changes.
2. Give workers disjoint skill sets, all edited in the worktree's `profiles/`.
3. Finish with `hsb-validate --working-tree`, `betterleaks dir` on each changed skill, and one PR via `git-workflow.sh change`.
4. Miguel prefers ONE PR for a multi-skill review batch. Subagent review findings must be web-verified before edits; unverifiable claims are dropped.
5. `golang-openapi` must stay OpenAPI 3.2-focused (swag = labelled legacy 2.0/3.1 appendix only).
6. **Multi-pass review → fix loop:** have each read-only reviewer write its FULL report to a file (e.g. `$TMPDIR/gapcheck/<group>.md`: file, line, exact old text, proposed new text, evidence) and pass that path to the fixer. Worker logs and chat summaries truncate, and fixers that only see fragments of a numbered list skip items. Re-run a gap-check pass after the first fix pass; it routinely finds real defects (broken examples, contradictory rules, wrong tool names).
7. **After fixes,** run `hsb-validate --working-tree` again and check that none of its secret warnings are in the changed skills. Push with `git-workflow.sh update`.
8. **After every `update`,** check that `git diff --name-status origin/main...HEAD` lists every intended skill file and nothing in `snapshots/`. `update` only auto-stages when the index is empty, so it can leave files untracked. Also wait for the `test`, `validate-skills` and `snapshots-frozen` checks to pass.
9. **After the merge,** check that the Tag Snapshot workflow passed. If it failed, there is no snapshot of that merge.
10. Verify tool/version claims (image tags, linter names, release dates) against primary sources before accepting a worker's edit; mark what stays unverified in the skill instead of asserting it.

## Pitfalls

- **Do not edit `~/.hermes/skills/` directly and then back-fill a PR.** This is
  the anti-pattern that this skill exists to prevent. The live corpus is the
  production environment; the git repo is the review gate.

- **Do not skip the approval gate** even for "mechanical" changes like adding
  tags or fixing typos. The user explicitly requires approval for corpus YAML.

- **Do not use raw `git push` or `gh pr create` directly.** Always go through
  `git-workflow.sh`. If it fails, report the failure — do not work around it.

- **Do not create branches with `+` in the name.** The user's memory notes that
  `git-workflow.sh init` fails for directory names containing `+` due to slug
  normalization.

- **Do not push without a PR.** The push and the PR creation are a single
  atomic step via `git-workflow.sh`.

- **Do not forget to sync after merge.** If the PR is merged but the live corpus
  is not updated, the corpus and the backup diverge silently.

## Quick reference: the gates as a checklist

```
[ ] 1. Read-only scan — analyzed corpus, prepared change plan
[ ] 2. Approval — presented plan, user said go
[ ] 3. Worktree — fresh branch from origin/main of hermes-skills-backup
[ ] 4. Edit — changes made in the worktree's profiles/, not live corpus
[ ] 5. Validate — hsb-validate --working-tree returns OK (0 errors)
[ ] 6. PR — pushed and PR opened via git-workflow.sh
[ ] 7. Sync — after merge, copied changed skills to live corpus
```

If any gate is not checked, the workflow is incomplete. Do not proceed past an
unchecked gate.
