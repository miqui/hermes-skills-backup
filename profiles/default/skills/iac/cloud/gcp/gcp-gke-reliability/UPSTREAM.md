# Upstream record: gcp-gke-reliability

## Source

- **Repository:** https://github.com/google/skills
- **Pinned commit:** `6b178b3d204f26def0ba36df99090e288b3ed469` (2026-12-31). The skill itself last changed in `e96bf84f3c` (2026-12-03).
- **Path:** `skills/cloud/gke-reliability/`, upstream skill version 1.0.3
- **License:** Apache-2.0, copied in `LICENSE`. The repository has no `NOTICE` file.

## Upstream files (SHA-256)

| File | SHA-256 |
|---|---|
| `SKILL.md` | `e52600103746376ca5ddb64043057d850142e6aeeabc2fd19454bc5a379eb8a6` |
| `references/attribution.md` | `8f69c567ca9f109ec3bb9b4f763c437e887afaa08f32a22a8d562ae8ccba8bb6` |

## Changes made here

1. The skill has the `gcp-` prefix, to match the other `gcp-*` skills.
2. The frontmatter uses the Hermes layout, and the description is cut to the 60 characters that the Hermes skill index shows.
3. `SKILL.md` has a "Hermes notes" block near the top. It maps skill names and gives replacement YAML for the disruption budget, shutdown and zone spread examples. It corrects upstream on budgets that block every eviction, shutdown times behind a load balancer, zone spread during outages and rollouts, and what Stateful HA does. It also adds advice on liveness probes, applying changes and the MCP server. Remove each correction once upstream fixes it.
4. The files in `references/` are identical to upstream.

## Updating

Compare upstream's `skills/cloud/gke-reliability/` with the hashes above, review the changes, and apply edits 1 to 3 again. Do not update automatically.
