# One skills folder, one git tag per snapshot

**Status:** approved 2026-12-29. Steps 1 and 2 merged in PRs #60 and #61.
**Date:** 2026-12-29

## Why

Each skill change currently adds a complete copy of the corpus in a new
`snapshots/<id>/` folder. Git treats every file as new, so the PR hides the real
change.

| PR #59 | Files | Lines |
|---|---|---|
| What GitHub showed | 1,408 | +380,997 |
| What actually changed in the skills | 11 | +744 / −6 |

This has three effects:

- Reviewers can't find the change, and CodeRabbit skips the PR because it is over
  its 100-file limit.
- Two PRs started from the same snapshot merge without a conflict, but the newer
  snapshot lacks the other PR's changes.
- The comment that should summarise the change has not worked since PR #44. GitHub
  now blocks its `pull_request_target` trigger by default on public repos.

## Goals

- A PR shows only the files that changed.
- Every snapshot is saved in git in full and can be restored exactly.
- Conflicting edits to a skill appear as a git conflict.
- `MANIFEST.json`, `skills-corpus.json` and `RESTORE.md` are generated, never
  committed.

## Not included

- Deleting or converting the 43 existing `snapshots/<id>/` folders.
- Publishing to S3 from CI. It stays a manual command.
- Changing the format of the manifest or the corpus.

## Approaches considered

| Approach | Trade-off |
|---|---|
| **One folder plus a tag per snapshot (chosen)** | Small PRs, and every tag is a complete snapshot. Restore and publish must learn to read tags. |
| Dated folders added by a bot after merge | Small PRs, but each snapshot adds about 1,400 files to the checkout and must commit its manifest. |
| Dated folders in PRs, plus a working summary comment | Smallest change, but PRs stay at about 1,400 files and changes can still be lost. |

## Design

### Layout

```text
profiles/default/skills/...   the whole corpus; edit skills here
profiles/<name>/skills/...    any named profiles
snapshots/<id>/...            the 43 existing snapshots; frozen
```

This is the same `profiles/` layout that snapshots already use.

### Snapshots are tags

After a merge to `main` that changes `profiles/`, CI validates the merged result
and tags that commit.

- **Name:** the commit's UTC time plus the first 8 characters of its SHA, for
  example `20261229T141054Z-81ec51e1`. This fits the existing ID format, and
  re-running CI on a commit gives the same name.
- **Validate again before tagging:** two PRs can each pass and still be invalid
  together.
- **If CI fails:** no tag is created. The workflow can be re-run by hand for that
  commit.
- **No concurrency group:** GitHub can cancel queued runs in a group, which would
  skip a tag.

### Building a snapshot from a tag

One shared function takes a tag and builds the familiar snapshot folder in a
temporary location: skill files, manifest, corpus and restore notes.

- Every file is checked against the hash git holds for it. A manifest generated
  from the same files cannot detect a bad copy by itself.
- `created_utc` and `generatedAt` use the tagged commit's time. The same tag and
  tool version therefore always produce the same files.

### Commands

| Command | Change |
|---|---|
| `hsb-restore`, `hsb-publish`, `hsb-verify`, `hsb-validate` | `--snapshot-id` accepts an old folder or a tag |
| `hsb-publish` | Defaults to the newest tag, or the newest old folder while there are no tags. Stops if `main` has skill changes that are not in it, unless `--snapshot-id` is given. |
| `hsb-validate` | New option to check the skills folder before committing |
| `hsb-snapshot` | `--output-dir` becomes required, so it no longer adds folders to `snapshots/` by default. New option to export a tag as a standalone folder. |
| `hsb-pr-delta` | Removed, with its workflow and tests. GitHub's own diff replaces it. |

If a tag is missing locally, the error says to run `git fetch --tags`. Restoring
must work from a shallow clone.

### Updating a skill

```bash
git switch main && git pull
git switch -c update-my-skill

SKILL=software-development/hono
mkdir -p "profiles/default/skills/$SKILL"
rsync -a --delete ~/.hermes/skills/"$SKILL"/ "profiles/default/skills/$SKILL/"
betterleaks dir "profiles/default/skills/$SKILL"
# validate the skills folder, commit, open a PR
```

The scratch restore step is no longer needed.

### Pull request checks

- Run the tests, as today.
- Build a temporary snapshot from the PR and validate it.
- Fail if the PR changes anything under `snapshots/`.
- Fail if a file in `profiles/` would be left out of the snapshot.

The weekly audit keeps checking the old folders and also checks the newest tag.

### Skill dates (`modifiedAt`)

This field uses file timestamps, which reset on every restore: 268 of the 272
skills in the current corpus share one timestamp. It will instead use the date of
the last commit that changed any file in the skill's folder.

- **Unchanged skills:** the move would give them all the same date. A small
  committed file will hold their earlier dates, taken from the old snapshots. A
  trial run found a date for all 272, spread over 9 days. Each is the first
  snapshot containing the current version, so the 31 dated 2026-07-25 may be older.
- **Moved skills:** moving a skill after the change counts as modifying it.
- **Shallow clones:** building the corpus needs full history, so it stops with an
  error rather than recording wrong dates.

### Keeping git copies exact

- Add a root `.gitattributes` that turns off line-ending conversion under
  `profiles/`.
- Limit the `build/` and `dist/` rules in `.gitignore` to the repo root. Otherwise
  git would silently leave out a skill's own `build/` or `dist/` folder.

### Repository settings

These need the repo owner:

- **Protect snapshot tags** from being changed or deleted. Without this, a tag is
  not a permanent record.
- **Protect `main`.** It has no branch protection today, although
  `docs/branch-protection.md` expects it.

## Rollout

1. **Tools and CI.** A normal, reviewable PR. It freezes `snapshots/`, so skill
   updates pause until step 2 merges. Restoring and publishing existing snapshots
   keep working. Includes the README and `docs/branch-protection.md`.
2. **Move the skills.** Copies the newest snapshot's `profiles/` to the repo root
   and adds the dates file. This is the last PR with about 1,400 files. It is
   checked by comparing file hashes with that snapshot's manifest, not by reading
   it. Merging it creates the first tag.
3. **Update the skills that describe the old process,** starting with
   `devops/hsb-skill-pr-delivery`. Five other skills mention this repo or its tools
   and need checking. This is also the first real test of a small PR.

**Rolling back:** publish or restore an earlier tag. To undo a change in the corpus
itself, revert its PR, which creates a new snapshot.

## Done when

- A PR that edits one skill lists only that skill's files.
- The first tag's file hashes match `20261229T141054Z-81ec51e1`, or the newest old
  snapshot at the time.
- Building the same tag twice gives identical files.
- An old folder and a new tag both restore and pass a publish dry run.
- Two PRs that edit the same lines of a skill conflict.
- A PR that adds a folder under `snapshots/` fails.

## Already tested

In a scratch repo, using the two newest snapshots:

- The branch diff was 11 files, +744 / −6.
- Exporting the tag gave all 1,405 files, byte for byte, including the 38
  executable ones.

Not tested: the CI workflows, tag protection, and how the explorer uses
`modifiedAt`, because its repo is not on this machine.

## Left to the implementer

Option names, the dates file's name and location, how git is called, and whether CI
skips checking out the old snapshots to save time.
