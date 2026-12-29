# Safe Hermes backup / restore

Use this when the goal is disaster recovery for a Hermes install **without leaking secrets**, for example in a Git repo. For a full local backup use `hermes backup` / `hermes import` instead; that zip contains `.env`, logins and session history, so keep it out of Git and shared storage.

## Recommended backup set

Back up only these classes of files from `$HERMES_HOME`:

- `memories/MEMORY.md`
- `memories/USER.md`
- `SOUL.md`
- `skills/`
- `config.yaml` after sanitizing any key/token/secret/password fields
- `shell-hooks-allowlist.json` if present

## Explicit exclusions

Do not include:

- `.env`
- `auth.json`
- `sessions/`
- `logs/`
- `state.db`, `state.db-wal`, `state.db-shm`
- `gateway_state.json`
- `channel_directory.json`
- `state-snapshots/`
- `cache/`
- `__pycache__/`, `.git/`, lockfiles, virtualenvs

## Practical repo workflow

For a Git-backed backup repo, keep:
- tracked sanitized state in a stable directory like `snapshot/`
- timestamped local archives in a gitignored directory like `backup-output/`

This lets the user review diffs before push while keeping historical local snapshots.

## Restore sequence

1. Reinstall Hermes.
2. Restore `config.yaml`, `memories/`, `skills/`, `SOUL.md`, and optional shell-hook allowlist.
3. Recreate secrets manually:
   - `.env`
   - `auth.json` or provider logins
   - `gh auth login`
   - `hermes auth add <provider>`
   - platform credentials/tokens
4. Run:
   - `hermes config check`
   - `hermes doctor`

## GitHub push pitfalls

### `gh repo create --source . --push` on a brand-new repo

This fails if the local repo has no commit yet. Safer sequence:

```bash
git init
# Stage only the intended paths, then read the list before committing
git add .gitignore README.md snapshot/
git status --short
git diff --cached | less
git commit -m "feat: initial safe hermes backup toolkit"
git branch -M main
gh repo create <owner>/<repo> --private --source . --remote origin
git push -u origin main
```

### SSH host key verification on first push

If the repo remote is `git@github.com:...` and the machine has never trusted GitHub's host key, first push may fail with:

```text
Host key verification failed.
```

Initialize trust first:

```bash
# Use the keys GitHub publishes over HTTPS. Plain `ssh-keyscan` output is
# unauthenticated, so appending it would trust whoever answers.
mkdir -p ~/.ssh && chmod 700 ~/.ssh
curl -fsSL https://api.github.com/meta | jq -r '.ssh_keys[] | "github.com \(.)"' >> ~/.ssh/known_hosts
chmod 600 ~/.ssh/known_hosts
```

Or run `ssh -T git@github.com` once and compare the fingerprint it shows with https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/githubs-ssh-key-fingerprints before you type `yes`.
