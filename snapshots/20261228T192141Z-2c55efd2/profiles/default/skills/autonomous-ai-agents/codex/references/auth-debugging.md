# Codex auth debugging

Use this when Codex is installed but `codex exec` fails with 401s.

## Observed symptom

A real failure mode on macOS:

- `codex exec 'Reply with exactly READY and nothing else.'`
- output shows provider `openai`
- websocket and HTTPS calls fail with:
  - `401 Unauthorized`
  - `Missing bearer or basic authentication in header`

This happens even when `OPENAI_API_KEY` is exported: `codex exec` uses a stored login or `CODEX_API_KEY` and does not read `OPENAI_API_KEY` (see https://developers.openai.com/codex/noninteractive).

## Fast triage

1. Verify Codex is installed:
   - `command -v codex`
   - `codex --version`
2. Verify the key is actually valid with OpenAI, independent of Codex.
3. Check for a stored login: `codex login status` (or `codex doctor`).
   To test whether a key is exported without printing it:
   - `printenv OPENAI_API_KEY >/dev/null && echo set || echo missing`
4. Re-test Codex in a temp git repo:
   - `TMP=$(mktemp -d) && cd "$TMP" && git init && codex exec 'Reply with exactly READY and nothing else.'`
5. If the key is valid but Codex still fails, register it (see Recovery paths) and re-test.

## Important distinction

A direct OpenAI API check can succeed while Codex still fails. That usually narrows the issue to Codex auth handling rather than key validity.

## Recovery paths

- Preferred when allowed: `( set -a; . ~/.hermes/.env; set +a; printenv OPENAI_API_KEY ) | codex login --with-api-key`
- If the user does not want Codex to store credentials locally, set `CODEX_API_KEY` for the single `codex exec` call. Commands Codex runs may be able to read it, so do not do this around untrusted code.

## User-facing conclusion template

- Codex installed: yes/no
- API key stored in Hermes env: yes/no
- Direct OpenAI API validation: pass/fail
- Standalone Codex working end-to-end: yes/no
- If no: note whether the blocker is a missing login, a rejected key, or the sandbox
