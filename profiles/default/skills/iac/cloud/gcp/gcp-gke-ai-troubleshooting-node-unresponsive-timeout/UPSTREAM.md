# Upstream record: gcp-gke-ai-troubleshooting-node-unresponsive-timeout

## Source

- **Repository:** https://github.com/google/skills
- **Pinned commit:** `a1997c6750fd9130f05c22ec68b7e0afff743cf4` (2026-12-30). The skill itself last changed in `d89f1432e5` (2026-12-11).
- **Path:** `skills/cloud/gke-ai-troubleshooting-node-unresponsive-timeout/`, upstream skill version 1.0.3
- **License:** Apache-2.0, copied in `LICENSE`. The repository has no `NOTICE` file.

## Upstream files (SHA-256)

| File | SHA-256 |
|---|---|
| `SKILL.md` | `8e1572164c95c3122bbf2fa431fe1cd43188457c4052a4c5a65d1528954439fc` |
| `references/attribution.md` | `95e978b0a8ff255277c973b6e49f19b7d91a91b87dd31d639ab11eb6a79cde60` |

## Changes made here

1. The skill has the `gcp-` prefix, to match the other `gcp-*` skills.
2. The frontmatter uses the Hermes layout, and the description is cut to the 60 characters that the Hermes skill index shows.
3. `SKILL.md` has a "Hermes notes" block near the top. It says which skill to use for other `NotReady` causes, fills two gaps (nodes with `Ready: False`, and host maintenance events), and adds advice on time windows, on saving evidence before a repair, and on how to use the kernel panic page. Remove each addition once upstream covers it.
4. The files in `references/` are identical to upstream.

## Updating

Compare upstream's `skills/cloud/gke-ai-troubleshooting-node-unresponsive-timeout/` with the hashes above, review the changes, and apply edits 1 to 3 again. Do not update automatically.
