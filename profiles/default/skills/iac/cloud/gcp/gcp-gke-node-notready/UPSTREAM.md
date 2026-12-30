# Upstream record: gcp-gke-node-notready

## Source

- **Repository:** https://github.com/google/skills
- **Pinned commit:** `a1997c6750fd9130f05c22ec68b7e0afff743cf4` (2026-12-30). The skill itself last changed in `e96bf84f3c` (2026-12-03).
- **Path:** `skills/cloud/gke-node-notready/`, upstream skill version 1.0.2
- **License:** Apache-2.0, copied in `LICENSE`. The repository has no `NOTICE` file.

## Upstream files (SHA-256)

| File | SHA-256 |
|---|---|
| `SKILL.md` | `7376dcc3d6cf6c671a3b337aa80916c3dd3f5131c8517d4426327523e25ce61f` |
| `references/attribution.md` | `adc46266465af975341afa3f50050fd3abd60d4eb2ee9168b08f413509489036` |

## Changes made here

1. The skill has the `gcp-` prefix, to match the other `gcp-*` skills.
2. The frontmatter uses the Hermes layout, and the description is cut to the 60 characters that the Hermes skill index shows.
3. `SKILL.md` has a "Hermes notes" block near the top. It maps skill names, protects the user's `kubectl` settings, sends frozen machines to `gcp-gke-ai-troubleshooting-node-unresponsive-timeout`, and corrects upstream on cordoned nodes, replacing a node, resource use, memory limits and boot disk changes. It also lists logs and causes that upstream leaves out. Remove each correction once upstream fixes it.
4. The files in `references/` are identical to upstream.

## Updating

Compare upstream's `skills/cloud/gke-node-notready/` with the hashes above, review the changes, and apply edits 1 to 3 again. Do not update automatically.
