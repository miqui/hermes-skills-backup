# CrewAI security

Checked 2026-12-25 against the linked advisory pages; upstream fix status of the unreleased items checked 2026-12-26. Advisories change: re-check https://github.com/crewAIInc/crewAI/security/advisories and run `pip-audit` on the project.

## Version floor

- `crewai` and `crewai-tools` **>=1.15.31**
- `crewai-files` **>=1.15.44**

These cover the latest releases named as fixes below. They do **not** close the items listed as fixed on main but not yet released.

## Fixed

| Advisory | Affected | Issue | Fixed in |
|---|---|---|---|
| [GHSA-wp6h-6xxh-g8fp](https://github.com/crewAIInc/crewAI/security/advisories/GHSA-wp6h-6xxh-g8fp) (High) | crewai, crewai-tools <=1.15.30; crewai-files <=1.15.43 | `CREWAI_DESERIALIZE_CALLBACKS` guard bypass, `NL2SQLTool` read-only bypasses, `FilePath` symlink containment bypasses | 1.15.31; files 1.15.44 |
| [GHSA-r7cq-p8qg-7h3w](https://github.com/crewAIInc/crewAI/security/advisories/GHSA-r7cq-p8qg-7h3w) (High) | crewai <1.15.29 | SQL filter injection in the default LanceDB memory backend (cross-scope read/delete) | 1.15.29 |
| [CVE-2026-62240 / GHSA-mr4r-hcgx-8p4h](https://github.com/advisories/GHSA-mr4r-hcgx-8p4h) | crewai-tools <1.15.1 | SSRF redirect bypass in scraping tools | 1.15.1 |
| [CVE-2026-120630](https://nvd.nist.gov/vuln/detail/CVE-2026-120630) | CrewAI <1.15.17 | SSRF guard bypass in URL fetching | 1.15.17 |

## Fixed on main, not yet released

Checked 2026-12-26: the latest release is 1.15.54 (2026-12-19), older than these fixes.

| Advisory | Affected | Issue | Fix on main (merged 2026-12-24) | Mitigation until released |
|---|---|---|---|---|
| [CVE-2026-112308](https://nvd.nist.gov/vuln/detail/cve-2026-112308) | crewai-tools through at least 1.15.54 | `SeleniumScrapingTool` never applies the private-address URL check | [PR #9262](https://github.com/crewAIInc/crewAI/pull/9262) | do not give it untrusted input; block egress to loopback, private, and cloud-metadata addresses |
| [CVE-2026-142180](https://nvd.nist.gov/vuln/detail/CVE-2026-142180) | crewai-files through at least 1.15.54 | SSRF: `FileUrl` fetches without host or IP validation | [PR #9991](https://github.com/crewAIInc/crewAI/pull/9991) | validate URLs yourself; same egress blocking |

- The Selenium fix does not stop the browser from sending a request to a private address on redirect, or DNS changes after the check. Keep egress rules even after upgrading.
- [PR #9989](https://github.com/crewAIInc/crewAI/pull/9989) (merged the same day, also unreleased) closes a bypass of the shared URL check that used a backslash in the host. Do not treat the check in 1.15.54 as a boundary for any URL tool.
- After upgrading, `CREWAI_TOOLS_ALLOWED_PRIVATE_HOSTS` can allow named internal hosts. Keep it unset when URLs are untrusted.

## Fix status UNVERIFIED

| Advisory | Issue | What is known |
|---|---|---|
| [CVE-2026-92206](https://nvd.nist.gov/vuln/detail/CVE-2026-92206) | RCE by unsafe reflection when loading a malicious agent from a repository (`load_agent_from_repository`) | no fixed version found |
| CVE-2026-[2275](https://nvd.nist.gov/vuln/detail/CVE-2026-2275), [2285](https://nvd.nist.gov/vuln/detail/CVE-2026-2285), [2286](https://nvd.nist.gov/vuln/detail/CVE-2026-2286), [2287](https://nvd.nist.gov/vuln/detail/CVE-2026-2287) | code-interpreter sandbox escapes, JSON loader file read, RAG tool SSRF | NVD lists no fixed version; `CodeInterpreterTool` was removed in 1.14.0; per-CVE fix mapping unconfirmed |
| [CVE-2026-37007](https://github.com/advisories/GHSA-V667-MXV8-67R8) | `FileWriterTool` path traversal, crewai-tools <=1.10.2rc1 | changelog 1.11.1 mentions a traversal fix; mapping unconfirmed |
| [CVE-2026-37009](https://nvd.nist.gov/vuln/detail/CVE-2026-37009) | `NL2SQLTool` SQL injection, 1.10.2rc1 | hardened in 1.14.2; further read-only bypasses fixed in 1.15.31; mapping unconfirmed |

## Hardening rules

- Treat scraping tools, RAG/loader tools, and file URLs as SSRF surfaces: prompt injection can choose the URL. Enforce egress rules outside the agent.
- `NL2SQLTool`: connect with a read-only database account and keep `allow_dml=False`.
- `custom:<name>` tools and repository-loaded agents run or import code. Use only trusted sources.
- Treat checkpoint files and serialized state as code-adjacent input. Set `CREWAI_DESERIALIZE_CALLBACKS=1` only for files you trust.
- Keep `CREWAI_TOOLS_ALLOW_UNSAFE_PATHS` unset.
- `before_tool_call` hooks fail open on unexpected exceptions; do not make a hook the only boundary.
