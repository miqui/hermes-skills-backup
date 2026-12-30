# Upstream record: gcp-cloud-sql-basics

## Source

- **Repository:** https://github.com/google/skills
- **Pinned commit:** `a1997c6750fd9130f05c22ec68b7e0afff743cf4` (2026-12-30). The skill itself last changed in `98fb078172` (2026-12-10).
- **Path:** `skills/cloud/cloud-sql-basics/`, upstream skill version 1.1.2
- **License:** Apache-2.0, copied in `LICENSE`. The repository has no `NOTICE` file.

## Upstream files (SHA-256)

| File | SHA-256 |
|---|---|
| `SKILL.md` | `932ec435df33ce3ab93c2212d0695e57545e016c3df1616b87ca2fdecdcd3efe` |
| `references/attribution.md` | `3b92915b1ec6ec501e52e7eeed79d3b0ad322eca3eec04500aca8afbbee4134d` |
| `references/cli-usage.md` | `9a53e5bc9df9b2b672d7301cc381740ba3dc4eceabb5df99a3ddaf2337037a13` |
| `references/client-library-usage.md` | `f357c75905d2452b77ebe384fddac3bf663a4d9a64a29fb2975136c1bd312181` |
| `references/core-concepts.md` | `1f559506dd603050729c46e6ee96fbd717d460f110a9ef70da8ae5395caa1646` |
| `references/dr-backups.md` | `e2680a8ed419a3b614a2798ef268ef0463d600500eedf304b4474429e1cf662b` |
| `references/iac-usage.md` | `e7755c5ea32aacaa5b9703d111e4c78a24f3667858af1dcfa2032caa52d64bc9` |
| `references/iam-security.md` | `7ab48bb1f40730bf6fd08ae6e04a3733a3ef1288bb88475c8c3407eb1237eb45` |
| `references/mcp-usage.md` | `62badd8345c41a18e4eca3831514779d582ef03347f1775c85aebfd05d814402` |

## Changes made here

1. The skill has the `gcp-` prefix, to match the other `gcp-*` skills.
2. The frontmatter uses the Hermes layout, and the description is cut to the 60 characters that the Hermes skill index shows.
3. `SKILL.md` has a "Hermes notes" block near the top. It separates this skill from `gcp-cloud-sql`, adds safety rules for restores, failovers, new instances and passwords, warns that SQL Server logins are not copied to replicas, and corrects five upstream points: the MySQL flag for point-in-time recovery, the missing replica failover command, how long on-demand backups last, a TLS mode that SQL Server does not support, and a `setIamPolicy` permission that `roles/cloudsql.admin` does not have. Remove each correction once upstream fixes it.
4. The files in `references/` are identical to upstream.

## Updating

Compare upstream's `skills/cloud/cloud-sql-basics/` with the hashes above, review the changes, and apply edits 1 to 3 again. Do not update automatically.
