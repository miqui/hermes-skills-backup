# hermes-skills-backup

Backup, validate, verify, and restore all [Hermes Agent](https://github.com) skill
profiles as portable, host-agnostic snapshots.

A snapshot is a plain directory tree plus a `MANIFEST.json` that records a
SHA-256 hash and size for every file. It never records hostnames, absolute
source paths, OS details, or credentials — it is safe to copy, diff, or hand
to someone else.

## Requirements

- Python >= 3.9
- PyYAML (installed automatically)

## Install

```bash
python -m venv .venv
.venv/bin/pip install -e ".[dev]"
```

This provides six console scripts: `hsb-snapshot`, `hsb-validate`,
`hsb-verify`, `hsb-restore`, `hsb-publish`, and `hsb-pr-delta`.

`hsb-publish` also needs boto3. The `dev` extra includes it; without `dev`,
install `".[s3]"`.

## Snapshot layout

```
snapshots/<snapshot-id>/
  MANIFEST.json
  RESTORE.md
  skills-corpus.json         <- generated from the copied default profile
  profiles/
    default/skills/          <- from <hermes-home>/skills
    <profile-name>/skills/   <- from <hermes-home>/profiles/<profile-name>/skills
```

Every profile — including `default` — lives under `profiles/<name>/skills`
inside the snapshot, so the schema is uniform regardless of how many named
profiles a given host has. A host with no named profiles produces a snapshot
containing only the `default` profile; hosts with additional profiles under
`~/.hermes/profiles/<name>/skills` get one `profiles/<name>/skills` tree per
profile.

`skills-corpus.json` is a generated, D3-compatible corpus document (schema:
`generatedAt`, `sourceRoot`, `stats`, `skills`, `tree`) built once, at
snapshot-creation time, from the **already-copied** `default` profile inside
that same snapshot — never from a later re-read of the live source tree, and
never fabricating metadata a skill doesn't provide (missing `author`,
`version`, `tags`, etc. are simply empty). It is listed in `MANIFEST.json`
under `root_artifacts` and is hash-verified by `hsb-verify`/`hsb-validate`
exactly like every profile file — a tampered, missing, or untracked
`skills-corpus.json` fails verification, it is never silently exempted.
Only the `default` profile is summarized; named profiles are out of scope
for this artifact.

Hidden/internal top-level entries under each skills directory (e.g.
`.curator_backups`, `.hub`, `.usage.json`) are excluded — these are Hermes
runtime bookkeeping, not skill content. Nested hidden files that are
legitimate skill assets (e.g. a skill's own `.gitkeep` or `.golangci.yml`)
are preserved. Symlinks are never followed or included, anywhere.

## Usage

### Create a snapshot

```bash
hsb-snapshot --hermes-home ~/.hermes --output-dir snapshots
```

Add `--snapshot-id <id>` to pin the id, or `--no-secrets-check` to skip the
best-effort secrets scan (only recommended when you've already confirmed any
flagged content is a documentation placeholder, not a live credential).

### Verify integrity

`hsb-verify` checks manifest schema/types, snapshot id format, SHA-256 of
every file, and exact manifest/on-disk correspondence (no missing or extra
files) — including the generated `skills-corpus.json` root artifact.

```bash
hsb-verify --snapshots-dir snapshots --snapshot-id <id>
hsb-verify --snapshots-dir snapshots --all
```

### Full validation

`hsb-validate` runs everything `hsb-verify` does, plus: YAML frontmatter
parsing and required-field checks on every `SKILL.md`, a likely-secrets scan
(reports file path + category only, never the matched value), and a check
for forbidden internal state files/dirs anywhere in the snapshot.

```bash
hsb-validate --snapshots-dir snapshots --snapshot-id <id>
hsb-validate --snapshots-dir snapshots --all
```

### Restore

Restores are **dry-run by default**. Nothing is written unless you pass
`--apply`, and you must always name an explicit target Hermes home — there
is no default target, so you can never accidentally overwrite `~/.hermes`.

```bash
# Dry run — prints the plan, changes nothing
hsb-restore --snapshots-dir snapshots --snapshot-id <id> \
  --target-hermes-home /path/to/target

# Apply
hsb-restore --snapshots-dir snapshots --snapshot-id <id> \
  --target-hermes-home /path/to/target --apply
```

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

`latest/` has one owner at a time. Running `npm run corpus:publish` in the
explorer repo replaces it with a corpus built from the live `~/.hermes/skills`.

To read the published corpus from a d3-hermes-skill-corpus checkout:

```bash
npm run corpus:pull                      # copy it into data/ for `npm run dev`
CORPUS_SOURCE=s3 npm run serve           # or serve it straight from S3
```

## Pull-request delta summary

Snapshots intentionally remain complete, standalone artifacts, so a snapshot
PR copies the whole current corpus even when only a few skills changed. On a
same-repository pull request that adds a snapshot, CI compares its manifest to
the immediately preceding snapshot and creates or updates one marked PR
comment listing only the **new**, **modified**, and **removed** skill roots.
It does not disclose content or secret-scanner matches.

Fork-originated PRs retain read-only validation but do not receive this
comment: the workflow deliberately avoids `pull_request_target` and does not
run untrusted PR code with write credentials.

`hsb-pr-delta` is the CI entry point. It requires `GITHUB_TOKEN`,
`GITHUB_REPOSITORY`, and a PR number; normally the workflow supplies those
values rather than users running it manually.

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
