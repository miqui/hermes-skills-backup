# Upstream record: serverless-framework

## Source

- **Repository:** https://github.com/serverless/agent-plugins, tag `v1.3.0`
- **Pinned commit:** `92983e3ee2321d9b445dd482007dfa3a308979f2`
- **Path:** `skills/serverless-framework/`, upstream skill version 7
- **Built from:** Serverless Framework 4.50.0 (`serverless/serverless` commit `7faae8178afc0d2f157ae5ab4e90f74d87e4cb4c`), 2026-12-16
- **License:** MIT, copied in `LICENSE`. The same files in `serverless/serverless` fall under the Serverless Customer Agreement, so update from `agent-plugins`.

## Upstream files (SHA-256)

| File | SHA-256 |
|---|---|
| `SKILL.md` | `173258b39d94adc93a344ede9266bc0e7116ea435e4090b90dcf82c8884bd00e` |
| `references/agent-commands.md` | `60ce3bf39b94c29bfbd3fc30c45fdb1e30b155ce06b82d713c5b940fc7676140` |
| `references/cli.md` | `3d591a51d511530bb3eedd41a4e4007348d847327a82c54893e27192fce27215` |
| `references/development-workflow.md` | `84f06e837b54f154d15765988901241ec4be8cdb937d104f1f0aea8abc31282d` |
| `references/multi-service.md` | `e2955085d3fe83ae123148b435527453945a229181d5c2f7abaf63c8bbe70817` |
| `references/package-json-scripts.md` | `8d96020e4e623c2524d72268f585954ae0d7908ca34da1e6e406160eb42bea79` |
| `references/python.md` | `9e3916c5f34405ed10cd0a141473eb1c67fcbc432e017903bffb72c8d34c1d78` |
| `references/serverless-yml.md` | `31ff830c43ead831d6fd331b3422b4b5b9252fe23d0048ef90e6502445df9142` |
| `references/web-apps.md` | `85f0eea5730fbbb5f7e55651a48ad9543e38946e5177f089cb154183e42b3d75` |

## Changes made here

1. The frontmatter uses the Hermes layout, and the description is cut to 60 characters, the width of the Hermes skill index.
2. `SKILL.md` has a "Hermes notes" block near the top. It includes corrections to `references/`, checked against the 4.50.0 docs and pip 26.3.1. Remove each one once upstream fixes it.
3. Everything under `references/` is identical to upstream.

## Updating

Upstream releases a new plugin version with each Framework release. Compare the new tag's `skills/serverless-framework/` with the hashes above, review the changes, and apply the two edits again. Do not update automatically.
