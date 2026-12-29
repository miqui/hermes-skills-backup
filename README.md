# hermes-skills-backup

Backup, validate, verify, and restore all [Hermes Agent](https://github.com) skill
profiles as portable, host-agnostic snapshots.

The skills live in one folder, `profiles/`, and every snapshot is a git tag on
this repository. A pull request therefore shows only the skills it changes, while
each tag still holds the complete corpus.

Any tag can be written out as a plain directory tree plus a `MANIFEST.json` that
records a SHA-256 hash and size for every file. It never records hostnames,
absolute source paths, OS details, or credentials — it is safe to copy, diff, or
hand to someone else.

> **Moving to this layout:** `profiles/` arrives in the next pull request. Until
> then there are no snapshot tags and skill updates are paused. The existing
> folders in `snapshots/` can still be restored and published.

## Requirements

- Python >= 3.9
- PyYAML (installed automatically)
- git, to use snapshot tags

## Install

```bash
python -m venv .venv
.venv/bin/pip install -e ".[dev]"
```

This provides six console scripts: `hsb-snapshot`, `hsb-validate`,
`hsb-verify`, `hsb-restore`, `hsb-tag`, and `hsb-publish`.

`hsb-publish` also needs boto3. The `dev` extra includes it; without `dev`,
install `".[s3]"`.

## Layout

```
profiles/                    <- the skills; edit them here
  default/skills/
  <profile-name>/skills/
snapshots/<snapshot-id>/     <- snapshots from before tags; frozen
```

After each merge to `main` that changes `profiles/`, CI validates the result and
tags it, for example `20261229T141054Z-81ec51e1`: the commit's UTC time and the
start of its SHA. Older snapshots stay as folders in `snapshots/`. Commands that
take `--snapshot-id` accept either kind.

Written out as a folder, a snapshot looks like this. The files marked "generated"
are never committed for new snapshots.

```
<snapshot-id>/
  MANIFEST.json              <- generated
  RESTORE.md                 <- generated
  skills-corpus.json         <- generated from the default profile
  profiles/
    default/skills/          <- <hermes-home>/skills
    <profile-name>/skills/   <- <hermes-home>/profiles/<profile-name>/skills
```

Every profile — including `default` — lives under `profiles/<name>/skills`
inside the snapshot, so the schema is uniform regardless of how many named
profiles a given host has. A host with no named profiles produces a snapshot
containing only the `default` profile; hosts with additional profiles under
`~/.hermes/profiles/<name>/skills` get one `profiles/<name>/skills` tree per
profile.

`skills-corpus.json` is a generated, D3-compatible corpus document (schema:
`generatedAt`, `sourceRoot`, `stats`, `skills`, `tree`) built from the
**already-copied** `default` profile inside that same snapshot — never from a
later re-read of the live source tree, and never fabricating metadata a skill doesn't provide (missing `author`,
`version`, `tags`, etc. are simply empty). It is listed in `MANIFEST.json`
under `root_artifacts` and is hash-verified by `hsb-verify`/`hsb-validate`
exactly like every profile file — a tampered, missing, or untracked
`skills-corpus.json` fails verification, it is never silently exempted.
Only the `default` profile is summarized; named profiles are out of scope
for this artifact. For a tag, `modifiedAt` is the date the skill last changed on
`main`. That needs the full git history, so building the corpus fails in a
shallow clone.

Hidden/internal top-level entries under each skills directory (e.g.
`.curator_backups`, `.hub`, `.usage.json`) are excluded — these are Hermes
runtime bookkeeping, not skill content. Nested hidden files that are
legitimate skill assets (e.g. a skill's own `.gitkeep` or `.golangci.yml`)
are preserved. Symlinks are never followed or included, anywhere.

## Usage

### Write a snapshot to a folder

```bash
# Export a tag as a standalone folder
hsb-snapshot --from-tag <id> --output-dir /path/to/exports

# Capture a Hermes home as it is now
hsb-snapshot --hermes-home ~/.hermes --output-dir /path/to/exports
```

When capturing a Hermes home, add `--snapshot-id <id>` to pin the id, or
`--no-secrets-check` to skip the best-effort secrets scan (only recommended when
you've already confirmed any flagged content is a documentation placeholder, not
a live credential). Skills that Hermes has archived (moved to `skills/.archive/`)
are left out.

To change the skills in this repository, follow
[Update skills and publish to S3](#update-skills-and-publish-to-s3) instead.

### Verify integrity

`hsb-verify` checks manifest schema/types, snapshot id format, SHA-256 of
every file, and exact manifest/on-disk correspondence (no missing or extra
files) — including the generated `skills-corpus.json` root artifact.

```bash
hsb-verify --snapshot-id <id>
hsb-verify --all
```

For a tag, every file is checked against the hash git holds for it. `--all`
checks the folders in `snapshots/`, not tags.

### Full validation

`hsb-validate` runs everything `hsb-verify` does, plus: YAML frontmatter
parsing and required-field checks on every `SKILL.md`, a likely-secrets scan
(reports file path + category only, never the matched value), and a check
for forbidden internal state files/dirs anywhere in the snapshot.

```bash
hsb-validate --working-tree        # profiles/ as it is on disk, before a commit
hsb-validate --snapshot-id <id>
hsb-validate --all
```

`--working-tree` fails if a file in `profiles/` would be left out of the snapshot,
for example because it is outside a `skills/` folder. It also names any skill files
that git ignores.

### Restore

Restores are **dry-run by default**. Nothing is written unless you pass
`--apply`, and you must always name an explicit target Hermes home — there
is no default target, so you can never accidentally overwrite `~/.hermes`.

```bash
# Dry run — prints the plan, changes nothing
hsb-restore --snapshot-id <id> \
  --target-hermes-home /path/to/target

# Apply
hsb-restore --snapshot-id <id> \
  --target-hermes-home /path/to/target --apply
```

If a tag is not found, run `git fetch --tags`. A shallow clone of one tag is
enough to restore it.

Restoring rebuilds, per profile:

- `default` → `<target-hermes-home>/skills`
- `<profile-name>` → `<target-hermes-home>/profiles/<profile-name>/skills`

The snapshot is fully re-verified before anything is staged, every file is
copied into a temporary staging directory and hash-checked again before
anything under the target is touched, and only the exact profile skills
directories being restored are ever replaced — nothing else under the
target, and nothing outside the target, is ever modified or deleted. See
[docs/branch-protection.md](docs/branch-protection.md) for the manual
restore runbook used alongside this project's GitHub branch protection.

### Update skills and publish to S3

Use this after editing skills in `~/.hermes/skills`. Only the skills you copy in
change, so archived skills and updates that never reached your live Hermes home
are kept.

Run it from the repo root with the virtual environment active
(`source .venv/bin/activate`). It also uses
[betterleaks](https://github.com/betterleaks/betterleaks) to scan for secrets.

1. **Start a branch.**

   ```bash
   git switch main && git pull
   git switch -c update-my-skill
   ```

2. **Copy in each skill you added or changed**, and scan it. Repeat for every
   skill. To remove a skill, delete its folder instead. You can also edit skills
   in `profiles/` directly.

   ```bash
   SKILL=software-development/hono      # path under ~/.hermes/skills
   mkdir -p "profiles/default/skills/$SKILL"
   rsync -a --delete ~/.hermes/skills/"$SKILL"/ "profiles/default/skills/$SKILL/"
   betterleaks dir "profiles/default/skills/$SKILL"
   ```

3. **Validate, commit and open a PR.** Placeholder keys in existing skill docs
   always produce some secret warnings. That is why step 2 scans your changes
   separately.

   ```bash
   hsb-validate --working-tree
   git add profiles && git commit
   ```

4. **Merge the PR.** The Tag Snapshot workflow validates the merged skills and
   tags them. If it fails, no tag is created. If a skill is invalid, merge a PR that
   fixes it, which gets its own tag. If the cause was the tools or CI, fix that,
   then run the workflow by hand with the merge commit's full SHA.

5. **Publish the new tag.** Check the snapshot id and skill count in the dry run
   first. `hsb-publish` uses the newest snapshot, and stops if `main` has skill
   changes that are not in it, unless you pass `--snapshot-id`.

   ```bash
   git switch main && git pull && git fetch --tags
   export AWS_PROFILE=<profile>
   hsb-publish --dry-run
   hsb-publish
   ```

To undo a change, revert its PR, which creates a new snapshot. To go back to an
earlier corpus in S3 straight away, publish its id with `--snapshot-id`.

### Publish the skill corpus to S3

`hsb-publish` uploads a snapshot's `skills-corpus.json` to the bucket that
[d3-hermes-skill-corpus](https://github.com/miqui/d3-hermes-skill-corpus)
reads. Only that file is uploaded, not the whole snapshot.

```bash
# Verify the newest snapshot and print the plan, without calling S3
hsb-publish --dry-run

# Upload it
AWS_PROFILE=<profile> hsb-publish
```

```text
s3://hermes-agent-skill-corpus/
  archive/<UTC timestamp>/skills-corpus.json   <- history copy, written first
  latest/skills-corpus.json                    <- what the explorer loads
```

The snapshot is re-verified, and the corpus is checked against the explorer's
own validation rules, before anything is uploaded.

- `--snapshot-id <id>` publishes a specific snapshot, for example to roll back.
  The default is the newest.
- `--bucket` / `CORPUS_S3_BUCKET` and `--region` / `AWS_REGION` override the
  defaults (`hermes-agent-skill-corpus`, `us-east-1`).
- `--no-archive` updates only `latest/`.

Credentials come from the AWS default chain and need `s3:PutObject` on
`latest/*` and `archive/*`. The bucket must already exist: this command never
creates or reconfigures it (`npm run corpus:publish` in the explorer repo does).

Avoid running `npm run corpus:publish` in the explorer repo as well: it replaces
`latest/` with that checkout's `data/skills-corpus.json`, which may be older.

To read the published corpus from a d3-hermes-skill-corpus checkout:

```bash
export AWS_PROFILE=<profile>

# Copy it into data/ (overwrites the checked-in file), then run locally
npm run corpus:pull && npm run dev

# Or serve it straight from S3
npm run build && CORPUS_SOURCE=s3 npm run serve
```

## Pull-request checks

- `test` runs the test suite.
- `validate-skills` runs `hsb-validate --working-tree`.
- `snapshots-frozen` fails if the PR changes anything in `snapshots/`.

A weekly audit re-checks the older snapshot folders and the newest tag.

## Development

```bash
.venv/bin/python -m pytest
```

Tests cover multi-profile capture, top-level exclusions, invalid YAML
frontmatter, tampered/mismatched manifests, dry-run vs. applied restores,
path-traversal / symlink safety, and the generated `skills-corpus.json`
artifact (D3-schema shape, derivation from the staged copy, tampering /
missing-artifact detection, and empty-default-profile behavior).

## License

MIT — see [LICENSE](LICENSE).
