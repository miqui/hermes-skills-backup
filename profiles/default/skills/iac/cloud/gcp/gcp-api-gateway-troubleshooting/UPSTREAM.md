# Upstream record: gcp-api-gateway-troubleshooting

## Source

- **Repository:** https://github.com/google/skills
- **Pinned commit:** `aa26401c87c91299c5482fe141509b6f802979a5` (2026-12-29). The skill itself last changed in `97e364b0c4` (2026-12-18).
- **Path:** `skills/cloud/api-gateway-troubleshooting/`, upstream skill version 1.2.1
- **License:** Apache-2.0, copied in `LICENSE`. The repository has no `NOTICE` file.

## Upstream files (SHA-256)

| File | SHA-256 |
|---|---|
| `SKILL.md` | `7262a466353f15f2cb9409405592fdd58abaeeccc2dc1427be53eb30a3ebcc20` |
| `references/attribution.md` | `c1ca116b587052d8dd865699657efdffbe6b50429d56dff0912fb78bec152998` |
| `references/auth-errors.md` | `22fe21412ffe56c098a1c6ec8f23220300830b138ef19800cd7c48c51ad3fdec` |
| `references/backend-routing-and-timeouts.md` | `8b9e23465700caeca543f6ba4ad44c6b36b0e96e90d3ae6b87237f3356c5d2cf` |
| `references/config-deployment-errors.md` | `0bdcd8f5c96c40f8d766ef7462302bc12a65167e35eb482bf5e23e351b2fd3cf` |
| `references/limits-and-escalation.md` | `31b877ddcdc86230890fdd3ff388c4c41d9b38601025f49b1ef6874e7c34da30` |
| `references/networking-domains-tls.md` | `7e0ef425722b09555d5af73f49ae2135adde025b6b28cad12fe3d812000167f9` |
| `references/triage-and-logs.md` | `05be0a5f034ad257f1c66a4f28ce950ae364e9773fe176bbf5cacf2c160c0fdd` |
| `scripts/validate_apigw_openapi.py` | `2206e68f0408f35c365b7eaefac87214c98f8c4ead34c81d4dfc590cd5eae538` |

## Changes made here

1. The skill is named `gcp-api-gateway-troubleshooting`, to match the other `gcp-*` skills and to tell it apart from the Amazon API Gateway ones.
2. The frontmatter uses the Hermes layout, and the description is cut to 60 characters, the width of the Hermes skill index.
3. `SKILL.md` has a "Hermes notes" block near the top. It includes corrections to `references/backend-routing-and-timeouts.md` and `references/config-deployment-errors.md`. Remove each one once upstream fixes it.
4. Everything under `references/` and `scripts/` is identical to upstream.

## Updating

Compare upstream's `skills/cloud/api-gateway-troubleshooting/` with the hashes above, review the changes, including the script, and apply edits 1 to 3 again. Do not update automatically.
