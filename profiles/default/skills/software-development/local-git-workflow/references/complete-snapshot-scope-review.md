# Corpus Change Scope Review

Use this before publishing corpus changes when the user approved a bounded change but the installed corpus may also contain older local edits.

## Why it matters

`hermes-skills-backup` keeps every skill in `profiles/`, and a PR contains only the skills copied in. Copying an installed skill brings all of its local edits, including ones nobody has reviewed. The review unit is therefore the **git diff**, not merely the newly authored file.

## Procedure

1. Copy in only the skills within the approved scope, then run `hsb-validate --working-tree`.
2. List the changes with `git status --short -uall profiles/`, which includes new files, and `git diff --stat origin/main -- profiles/`.
3. Report added, modified, and removed paths grouped by skill root. Do not report secret-scanner match values.
4. Classify every change as either:
   - within the user's approved scope;
   - an earlier, independent edit to the installed skill; or
   - unexplained.
5. If independent or unexplained changes exist, pause before staging and ask for one explicit decision:
   - include them in this PR;
   - leave them out and review them separately; or
   - explicitly restore the installed files to the prior approved state.
6. Stage only the approved skill folders under `profiles/`. Verify that nothing under `snapshots/` changed and that no unstaged changes remain before the publication wrapper runs.

## Safety constraints

- Never silently drop part of a skill. Leaving a change out is the user's decision.
- Never revert installed corpus files without explicit approval; they may represent valid work from another session.
- If the user approves inclusion, name the unrelated changes in the PR summary.
- Keep secret-scanner comparisons value-safe: use path/category metadata, not matched values.
