# Upstream record: gcp-gcloud

## Source

- **Repository:** https://github.com/google/skills
- **Pinned commit:** `a1997c6750fd9130f05c22ec68b7e0afff743cf4` (2026-12-30). The skill itself last changed in `0aa88eec84` (2026-12-15).
- **Path:** `skills/cloud/gcloud/`, upstream skill version 1.0.6
- **License:** Apache-2.0, copied in `LICENSE`. The repository has no `NOTICE` file.

## Upstream files (SHA-256)

| File | SHA-256 |
|---|---|
| `SKILL.md` | `ac2073b917877468e4b238dec7ead07ac5ee167d8c58dbd4168db0147b6f9f22` |
| `references/attribution.md` | `eb1fd36307c413d79d6030ff26f835c75f2f064f52d3277c8bad8d71acf72141` |
| `references/cli-usage.md` | `b922d8bf896aaa661587eaa2b1637147ee0827a81ac285854e4146b120ff562d` |
| `references/mcp-usage.md` | `04645f54167f5cd917baa2e5caab91a9db9f56451fef7145c1361cc7e050f5b1` |

## Changes made here

1. The skill has the `gcp-` prefix, to match the other `gcp-*` skills.
2. The frontmatter uses the Hermes layout, and the description is cut to the 60 characters that the Hermes skill index shows.
3. `SKILL.md` has a "Hermes notes" block near the top. It asks for approval on more commands than upstream does, protects the user's own `gcloud` settings, maps tool names to Hermes, and corrects three upstream points: what `--quiet` answers, which sign-in steps belong to `--no-browser`, and how `--filter` treats spaces and `:`. Remove each correction once upstream fixes it.
4. The files in `references/` are identical to upstream.

## Updating

Compare upstream's `skills/cloud/gcloud/` with the hashes above, review the changes, and apply edits 1 to 3 again. Do not update automatically.
