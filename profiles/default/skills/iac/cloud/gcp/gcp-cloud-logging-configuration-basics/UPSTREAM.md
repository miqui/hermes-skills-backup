# Upstream record: gcp-cloud-logging-configuration-basics

## Source

- **Repository:** https://github.com/google/skills
- **Pinned commit:** `aa26401c87c91299c5482fe141509b6f802979a5` (2026-12-29). The skill itself last changed in `98fb078172` (2026-12-10).
- **Path:** `skills/cloud/cloud-logging-configuration-basics/`, upstream skill version 1.0.5
- **License:** Apache-2.0, copied in `LICENSE`. The repository has no `NOTICE` file.

## Upstream files (SHA-256)

| File | SHA-256 |
|---|---|
| `SKILL.md` | `0f0b3cb7194a5b528f0dd0d7cbf9eb8bf4edf3038b498cfe062aa4fbda9106aa` |
| `references/attribution.md` | `232412d64cb3c7eae68f2bf9b0cb140a58b7e268bb430666807b0969120f717c` |

## Changes made here

1. The skill has the `gcp-` prefix, to match the other `gcp-*` skills.
2. The frontmatter uses the Hermes layout, and the description is cut to the 60 characters that the Hermes skill index shows.
3. `SKILL.md` has a "Hermes notes" block near the top. It corrects three upstream commands: the `_Default` view update, which Google's docs rule out; the sink destination, which lacks its `logging.googleapis.com/` prefix; and the sampling exclusion, which `gcloud` can't parse. Remove each one once upstream fixes it.
4. `references/attribution.md` is identical to upstream.

## Updating

Compare upstream's `skills/cloud/cloud-logging-configuration-basics/` with the hashes above, review the changes, and apply edits 1 to 3 again. Do not update automatically.
