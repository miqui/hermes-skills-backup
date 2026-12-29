# Upstream record: serverless-mcp

## Source

- **Repository:** https://github.com/serverless/agent-plugins, tag `v1.3.0`
- **Pinned commit:** `92983e3ee2321d9b445dd482007dfa3a308979f2`
- **Path:** `skills/serverless-mcp/`, upstream skill version 5
- **Built from:** Serverless Framework 4.50.0 (`serverless/serverless` commit `7faae8178afc0d2f157ae5ab4e90f74d87e4cb4c`), 2026-12-16
- **License:** MIT, copied in `LICENSE`. The same files in `serverless/serverless` fall under the Serverless Customer Agreement, so update from `agent-plugins`.

This replaces the August 2026 copy (upstream version 1, commit `eb64c852316c112edcb7aafefa029544ea8c903d` of `serverless/serverless`).

## Upstream files (SHA-256)

| File | SHA-256 |
|---|---|
| `SKILL.md` | `71eb319ca0fd60001618565bc2d89eb3b3d57c325c08b2875b80658017cfc5f8` |
| `references/config.md` | `3cf388c0242c5046933720decc64e7584ba3003bbb8aaab59aa907b6bcb3db38` |
| `references/dev-mode.md` | `e3cb96c678e8371b2a67539811dec1401042b85624e70c292861485b884c91b9` |
| `references/server-code.md` | `7ef66aa5391f0b28609f86ba94254c1e329b833fd615c113b45c258b10c1311c` |
| `references/testing.md` | `962e0f1dd1e0c9ad8cfd4df4a27f60404054be969b86c3a1501c435988a4c85f` |
| `references/troubleshooting.md` | `e97865947f08d13b82846fb8b29530b79951faf9544b79fe9cbdc48fe613bad6` |

## Changes made here

1. The frontmatter uses the Hermes layout, and the description is cut to 60 characters, the width of the Hermes skill index.
2. `SKILL.md` has a "Hermes notes" block near the top. It adds JWT authorizers, which upstream version 5 does not cover, from the Serverless Framework 4.50.0 docs. It also corrects the authorizer `type` list in `references/config.md` and the access-control probe in `references/testing.md`. Remove each note once upstream covers it.
3. Everything under `references/` is identical to upstream.

## Updating

Upstream releases a new plugin version with each Framework release. Compare the new tag's `skills/serverless-mcp/` with the hashes above, review the changes, and apply the two edits again. Do not update automatically.
