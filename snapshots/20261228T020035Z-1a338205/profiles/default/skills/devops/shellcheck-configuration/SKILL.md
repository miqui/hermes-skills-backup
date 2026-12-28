---
name: shellcheck-configuration
description: Configure ShellCheck, run it in CI, and fix its warnings.
version: 2.0.0
author: Community, revised by Hermes Agent
license: MIT
platforms: [macos, linux]
metadata:
  hermes:
    tags: [shellcheck, linting, bash, shell, static-analysis, quality, ci-cd]
    related_skills: [bash-defensive-patterns, github-actions-ci]
---

# ShellCheck Configuration Skill

Sets up ShellCheck for a repository, wires it into hooks and CI, and explains the warnings people hit most. It does not cover writing shell scripts from scratch; use `bash-defensive-patterns` for that. Checked against ShellCheck 0.12.0.

## When to Use

- Adding shell linting to a repository, a Git hook, or CI
- Writing or fixing a `.shellcheckrc`
- Deciding whether to fix or suppress a warning

Don't use for zsh or fish scripts. ShellCheck supports only sh, bash, dash, ksh and busybox.

## Prerequisites

```bash
brew install shellcheck              # macOS
sudo apt-get install -y shellcheck   # Debian/Ubuntu, often an older release
uv tool install shellcheck-py        # any platform, current release
shellcheck --version
```

## How to Run

Run through the `terminal` tool:

```bash
shellcheck script.sh                    # human-readable
shellcheck -x script.sh                 # also follow sourced files
shellcheck -S warning script.sh         # ignore info and style findings
git ls-files -z '*.sh' | xargs -0 shellcheck   # every tracked script
```

The exit status is 0 when clean, 1 when there are findings, and 2 or higher when ShellCheck could not process a file or was called incorrectly.

## Quick Reference

| Flag | Use |
|---|---|
| `-s bash` | Set the dialect when there is no shebang |
| `-e SC1091,SC2119` | Exclude codes |
| `-o all` or `-o name` | Enable optional checks |
| `-S error\|warning\|info\|style` | Minimum severity |
| `-x`, `-P SCRIPTDIR` | Follow `source`, and where to look |
| `-f gcc\|json1\|checkstyle\|diff\|quiet` | Output format |
| `--list-optional` | List the optional checks |
| `--norc`, `--rcfile FILE` | Ignore or choose the rc file |

The only environment variable is `SHELLCHECK_OPTS`, which is prepended to every invocation:

```bash
export SHELLCHECK_OPTS='--shell=bash --exclude=SC2016'
```

## Procedure

1. **Add `.shellcheckrc` at the repository root.** ShellCheck looks in the script's directory, then each parent directory.

   ```
   # Follow `source`d files, relative to the script
   external-sources=true
   source-path=SCRIPTDIR

   # Optional checks worth having on
   enable=avoid-nullary-conditions
   enable=check-unassigned-uppercase
   enable=check-set-e-suppressed
   ```

   Don't disable SC2086 project-wide. Unquoted expansions are the most common source of real bugs.

2. **Fix the findings.** The usual ones:

   | Code | Meaning | Fix |
   |---|---|---|
   | SC2086 | Unquoted expansion splits and globs | `"$var"`; for a list use an array and `"${list[@]}"` |
   | SC2046 | Unquoted `$(...)` splits | `"$(cmd)"` |
   | SC2206 | Unquoted words in an array assignment | `read -r -a arr <<< "$s"` or `mapfile -t arr < <(cmd)` |
   | SC2115 | `rm -rf "$dir/"*` can become `/*` | `rm -rf "${dir:?}/"*` |
   | SC2181 | Checking `$?` afterwards | `if cmd; then` |
   | SC2015 | `A && B \|\| C` runs C if B fails | Use `if`/`else` |
   | SC2012 | Parsing `ls` | Use a glob or `find` |
   | SC2009 | Grepping `ps` | Use `pgrep -f name` |
   | SC2016 | `$x` in single quotes is literal | Use double quotes if you meant to expand it |
   | SC2154 | Variable is never assigned | Fix the typo, or assign it |
   | SC1091 | Sourced file was not followed | Use `-x`, or a `source=` directive |
   | SC3010 | `[[ ]]` in a `sh` script | Use `[ ]`, or a bash shebang |
   | SC3043 | `local` in a `sh` script | Avoid it, or use a bash shebang |

   Every code has a page at `https://www.shellcheck.net/wiki/SC2086`.

3. **Suppress narrowly, with a reason.** A directive applies to the next command only. Placed right after the shebang, it applies to the whole file.

   ```bash
   # shellcheck disable=SC2086  # flags are meant to split
   run_tool $EXTRA_FLAGS

   # shellcheck source=./lib/helper.sh
   source "$LIB_DIR/helper.sh"
   ```

4. **Add a pre-commit hook.** With the pre-commit framework:

   ```yaml
   repos:
     - repo: https://github.com/shellcheck-py/shellcheck-py
       rev: v0.12.0.1   # run `pre-commit autoupdate` for the newest tag
       hooks:
         - id: shellcheck
   ```

   Or as a plain Git hook:

   ```bash
   #!/usr/bin/env bash
   # .git/hooks/pre-commit
   set -euo pipefail
   files=()
   while IFS= read -r -d '' f; do files+=("$f"); done \
     < <(git diff --cached --name-only -z --diff-filter=ACM -- '*.sh')
   if (( ${#files[@]} )); then shellcheck "${files[@]}"; fi
   ```

5. **Add it to CI.** GitHub's Ubuntu runners already include ShellCheck.

   ```yaml
   name: ShellCheck
   on:
     push:
       branches: [main]
     pull_request:
   permissions:
     contents: read
   jobs:
     shellcheck:
       runs-on: ubuntu-latest
       steps:
         - uses: actions/checkout@v7
         - run: git ls-files -z '*.sh' | xargs -0 --no-run-if-empty shellcheck
   ```

   GitLab CI:

   ```yaml
   shellcheck:
     stage: lint
     image: koalaman/shellcheck-alpine:stable
     script:
       - find . -type f -name '*.sh' -exec shellcheck {} +
   ```

## Pitfalls

- **`find ... -exec shellcheck {} \;` always passes.** `find` ignores the exit status with `\;`, so CI stays green. Use `-exec ... {} +` or `xargs`.
- **`SHELLCHECK_SHELL`, `SHELLCHECK_STRICT` and `SHELLCHECK_CONFIG` do not exist.** They are silently ignored. Use `SHELLCHECK_OPTS` or `.shellcheckrc`.
- **`--shell=sh` on a bash script** reports valid bash as errors. Match the shebang.
- **`-o all`** turns on checks that contradict each other's style. Pick them by name.
- **A `disable` between the shebang and the first command is file-wide**, which is easy to do by accident.

## Verification

This must report SC2086 and exit with status 1:

```bash
printf '#!/bin/bash\nrm $1\n' | shellcheck -
```
