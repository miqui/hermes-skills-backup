# Upstream record: gcp-compute-vm-creation

## Source

- **Repository:** https://github.com/google/skills
- **Pinned commit:** `6b178b3d204f26def0ba36df99090e288b3ed469` (2026-12-31). The skill itself last changed in `d89f1432e5` (2026-12-11).
- **Path:** `skills/cloud/compute-vm-creation/`, upstream skill version 1.1.2
- **License:** Apache-2.0, copied in `LICENSE`. The repository has no `NOTICE` file.

## Upstream files (SHA-256)

| File | SHA-256 |
|---|---|
| `SKILL.md` | `d8ab72272e59bf68f1280b76a375dd91c2da9dfcb43d98f989bf222106fd9d78` |
| `references/attribution.md` | `3f6565f81f6cecdf880c2328edc29f3d477ab438591d8fa8cc82adf4b15f07bd` |
| `references/templates.md` | `103e2db0d9c3aa30a004ba519be5ca6fa86d1b30cebf91a33554204ffa0fff2b` |

## Changes made here

1. The skill has the `gcp-` prefix, to match the other `gcp-*` skills.
2. The frontmatter uses the Hermes layout, and the description is cut to the 60 characters that the Hermes skill index shows.
3. `SKILL.md` has a "Hermes notes" block near the top. It corrects upstream on deleting VMs and their disks, confirmation prompts, networking for `X4` and Debian on `C4D` bare metal. It adds the roles needed to log in, the global GPU quota, a Secure Boot check for GPU VMs, the cost of Cloud NAT and links to related skills. Remove each correction once upstream fixes it.
4. The delete commands are changed in three places: step 8 and the guardrails in `SKILL.md`, and the Spot section of `references/templates.md`. Upstream's `--delete-disks=all` also deletes data disks that were set to be kept, so it is replaced with `--keep-disks=data`, and `--project` is added. The sentence after the command in step 8 is rewritten to match.
5. `gcloud services enable` in the prerequisites of `SKILL.md` has `--project` added. The notes skip upstream's `gcloud config set project`, so without it the API could be enabled in the wrong project.
6. The rest of `references/` is identical to upstream.

## Updating

Compare upstream's `skills/cloud/compute-vm-creation/` with the hashes above, review the changes, and apply edits 1 to 5 again. Do not update automatically.
