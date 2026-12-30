# Upstream record: gcp-api-gateway-backend-security-and-rate-limiting

## Source

- **Repository:** https://github.com/google/skills
- **Pinned commit:** `aa26401c87c91299c5482fe141509b6f802979a5` (2026-12-29). The skill itself last changed in `98fb078172` (2026-12-10).
- **Path:** `skills/cloud/api-gateway-backend-security-and-rate-limiting/`, upstream skill version 1.1.2
- **License:** Apache-2.0, copied in `LICENSE`. The repository has no `NOTICE` file.

## Upstream files (SHA-256)

| File | SHA-256 |
|---|---|
| `SKILL.md` | `152bd181390eb4b25990eb680521ce725bb49f201a310cc0795f935d59b02dc6` |
| `references/attribution.md` | `f949724cf3deab993ba19f7d691f4c57a0afa9c282d2ab75ac9c7d68e069e3f0` |
| `references/backend-security.md` | `69815a0bfbf88d1c16b034c4f35e971a79c87fb766c31380216e3442f0d6bde3` |
| `references/client-authentication.md` | `3910c51e3bfcdfa3b1db70bf00e4ffff307f1a35c2c9f8fa446939372d208f13` |
| `references/mcp-traffic-security.md` | `d24ace95b39d83ea6e1d0e8eb700053618e85c287734ed362b82de669b014c9c` |
| `references/quotas-and-rate-limiting.md` | `34b91c85297111f26184dbdb08ce90d316b4526d5a725f4fd2e3a8739ad40e76` |
| `scripts/check_quota_metrics.py` | `7cf94143bdc661e85a686dc7ba6276829b671aecdf83783127aec87e660d4073` |

## Changes made here

1. The skill has the `gcp-` prefix, to match the other `gcp-*` skills.
2. The frontmatter uses the Hermes layout, and the description is cut to the 60 characters that the Hermes skill index shows.
3. `SKILL.md` has a "Hermes notes" block near the top. It includes corrections to `references/backend-security.md`, `references/client-authentication.md` and `references/quotas-and-rate-limiting.md`, and two gaps in `scripts/check_quota_metrics.py`. Remove each one once upstream fixes it.
4. Everything under `references/` and `scripts/` is identical to upstream.

## Updating

Compare upstream's `skills/cloud/api-gateway-backend-security-and-rate-limiting/` with the hashes above, review the changes, including the script, and apply edits 1 to 3 again. Update `gcp-api-gateway-troubleshooting` at the same time, because the two refer to each other. Do not update automatically.
