# Single-Folder Snapshots: Tools and CI Implementation Plan

> **Status:** implemented in PR #60. Review changed some details from this plan, mainly that `hsb-publish` stops instead of warning. The spec and the code are current.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let every `hsb-*` command use a git tag as a complete snapshot, and have CI validate and tag the single `profiles/` folder.

**Architecture:** A new module reads `profiles/` straight from git objects and checks each file against its git hash. A second module turns any commit into the existing snapshot folder format in a temporary directory, so the current verify, validate, restore and publish code keeps working on ordinary folders. CI calls the same commands.

**Tech Stack:** Python >= 3.9 standard library, PyYAML, the `git` command line, pytest, GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-29-single-folder-snapshots-design.md`

**Scope:** Rollout step 1 only. Moving the skills (step 2) and updating skills that describe the old process (step 3) get their own plans.

## Global Constraints

- Python >= 3.9. No new dependencies.
- Skills live in `profiles/<name>/skills/...` at the repo root. `snapshots/<id>/` is frozen, and all 43 folders must stay restorable.
- Snapshot ID: the commit's committer time in UTC plus the first 8 characters of its SHA, matching the existing `SNAPSHOT_ID_RE` (`^\d{8}T\d{6}Z-[0-9a-f]{8}$`).
- The manifest and corpus formats do not change. `MANIFEST.json`, `skills-corpus.json` and `RESTORE.md` are never committed outside `snapshots/`.
- The same tag and tool version always produce identical files.
- Restore must work from a shallow clone.
- Check an ID against `SNAPSHOT_ID_RE` before passing it to git, and always refer to tags as `refs/tags/<id>`.
- Expected failures print one `✗ ...` line to stderr and return non-zero, with no traceback.
- Run tests with `python -m pytest -q` from an environment with `.[dev]` installed. Baseline: 66 passed.

## Review Focus

1. **A skill file that git ignores** (for example `.coverage`) would be silently missing from the snapshot. Expected: `hsb-validate --working-tree` names it. Task 4.
2. **A tag that exists on GitHub but was never fetched.** Expected: the error says to run `git fetch --tags`. Task 3.
3. **A shallow clone.** Expected: restore works, while publish stops and explains, because skill dates would be wrong. Task 3.
4. **File names with spaces or non-ASCII characters.** Expected: exported with the same name and bytes. Task 1.
5. **A symlink committed under `profiles/`.** Expected: rejected on the PR and at export, never followed. Tasks 1 and 4.

## File Structure

| File | Responsibility |
|---|---|
| `src/hermes_skills_backup/gitsource.py` (new) | Everything that runs git: IDs, tags, reading files, dates |
| `src/hermes_skills_backup/tagged.py` (new) | Commit or working tree to snapshot folder; find a snapshot by ID |
| `src/hermes_skills_backup/tag.py` (new) | `hsb-tag` command |
| `snapshot.py`, `corpus.py` | Accept fixed times and skill dates |
| `restore.py`, `verify.py`, `validate.py`, `publish.py` | Open snapshots through `tagged.py` |
| `pr_delta.py`, `tests/test_pr_delta.py`, `publish-skill-delta.yml` | Deleted |
| `.github/workflows/validate-approved-pr.yml` | PR checks and weekly audit |
| `.github/workflows/tag-snapshot.yml` (new) | Tags a merge to `main` |

---

### Task 1: Read skills from git

**Files:**
- Create: `src/hermes_skills_backup/gitsource.py`
- Modify: `tests/conftest.py`
- Test: `tests/test_gitsource.py`

**Interfaces:**
- Consumes: `SNAPSHOT_ID_RE`, `PROFILES_DIRNAME`, `safe_relpath_join` from `common.py`.
- Produces:
  - `class GitSourceError(RuntimeError)`
  - `find_repo(path: Path) -> Optional[Path]`: top level of the repo holding `path` or its nearest existing parent; `None` if there is none or git is not installed
  - `resolve_commit(repo: Path, ref: str) -> str`: full SHA
  - `commit_time(repo: Path, commit: str) -> datetime`: committer time, UTC
  - `snapshot_id_for_commit(repo: Path, commit: str) -> str`
  - `list_snapshot_tags(repo: Path) -> List[str]`: sorted, only names matching `SNAPSHOT_ID_RE`
  - `export_profiles(repo: Path, commit: str, dest: Path) -> int`: writes `dest/profiles/...`, returns the file count
- Test fixture `skills_repo -> Path`, and helper `commit_all(repo: Path, message: str, when: str) -> str` returning the SHA. Later tasks use both.

- [ ] **Step 1: Add the fixture to `tests/conftest.py`**

`skills_repo` is a git repo on branch `main` in `tmp_path / "repo"`. It has `profiles/default/skills/category-a/{skill-alpha,skill-beta}` and `profiles/acme/skills/category-b/skill-gamma`, written with the existing `_write_skill`, and one commit dated `2026-12-29T14:10:54+00:00`. `skill-alpha` also has an executable `run.sh`. Set `GIT_CONFIG_GLOBAL=/dev/null`, `GIT_CONFIG_NOSYSTEM=1` and author and committer names and emails through `monkeypatch.setenv`, so personal git settings cannot affect tests. `commit_all` stages everything and sets both git dates to `when`.

- [ ] **Step 2: Write the failing tests**

```python
def test_snapshot_id_comes_from_commit_time_and_sha(skills_repo):
    sha = gitsource.resolve_commit(skills_repo, "HEAD")
    assert gitsource.snapshot_id_for_commit(skills_repo, sha) == f"20261229T141054Z-{sha[:8]}"

def test_snapshot_id_converts_to_utc(skills_repo):
    (skills_repo / "note").write_text("x")
    sha = commit_all(skills_repo, "tz", "2026-12-30T01:00:00+02:00")
    assert gitsource.snapshot_id_for_commit(skills_repo, sha).startswith("20261229T230000Z-")

def test_list_snapshot_tags_ignores_other_tags(skills_repo):
    for name in ("v1.0", "20261229T141054Z-bbbbbbbb", "20261228T000000Z-aaaaaaaa"):
        subprocess.run(["git", "-C", str(skills_repo), "tag", name], check=True)
    assert gitsource.list_snapshot_tags(skills_repo) == [
        "20261228T000000Z-aaaaaaaa", "20261229T141054Z-bbbbbbbb"]

def test_export_is_exact(skills_repo, tmp_path):
    base = skills_repo / "profiles/default/skills/category-a/skill-alpha"
    (base / "notes é 1.md").write_bytes(b"a\r\nb\n")
    (base / ".gitattributes").write_text("*.md text eol=lf export-ignore\n")
    # Store the CRLF bytes as they are, so any conversion on export shows up.
    subprocess.run(["git", "-C", str(skills_repo), "config", "core.autocrlf", "false"], check=True)
    sha = subprocess.run(
        ["git", "-C", str(skills_repo), "hash-object", "-w", "--no-filters", str(base / "notes é 1.md")],
        check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "-C", str(skills_repo), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(skills_repo), "update-index", "--cacheinfo",
        f"100644,{sha},profiles/default/skills/category-a/skill-alpha/notes é 1.md"], check=True)
    subprocess.run(["git", "-C", str(skills_repo), "commit", "-qm", "bytes"], check=True)

    count = gitsource.export_profiles(skills_repo, "HEAD", tmp_path / "out")

    out = tmp_path / "out/profiles/default/skills/category-a/skill-alpha"
    assert (out / "notes é 1.md").read_bytes() == b"a\r\nb\n"
    assert os.access(out / "run.sh", os.X_OK)
    assert not os.access(out / "SKILL.md", os.X_OK)
    assert count == sum(1 for p in (tmp_path / "out").rglob("*") if p.is_file())

def test_export_rejects_symlinks(skills_repo, tmp_path):
    (skills_repo / "profiles/default/skills/category-a/link").symlink_to("/etc/hosts")
    commit_all(skills_repo, "link", "2026-12-29T15:00:00+00:00")
    with pytest.raises(gitsource.GitSourceError, match="category-a/link"):
        gitsource.export_profiles(skills_repo, "HEAD", tmp_path / "out")

def test_export_without_profiles_folder(tmp_path, skills_repo):
    shutil.rmtree(skills_repo / "profiles")
    (skills_repo / "README").write_text("x")
    commit_all(skills_repo, "gone", "2026-12-29T15:00:00+00:00")
    with pytest.raises(gitsource.GitSourceError, match="no profiles/ folder"):
        gitsource.export_profiles(skills_repo, "HEAD", tmp_path / "out")

def test_find_repo_outside_git(tmp_path):
    assert gitsource.find_repo(tmp_path / "missing" / "dir") is None
```

- [ ] **Step 3: Run them and see them fail**

Run: `python -m pytest tests/test_gitsource.py -q`
Expected: collection error, `cannot import name 'gitsource'`

- [ ] **Step 4: Implement `gitsource.py`**

Use one private helper for `git -C <repo> ...` that captures bytes and turns a failure into `GitSourceError` with git's message.

For `export_profiles`, list files with `git ls-tree -r -z --full-tree <commit> -- profiles/`, then read them all with one `git cat-file --batch` call. Pass its input through `subprocess.run(input=...)`, which avoids a pipe deadlock. Do not use `git archive`: `.gitattributes` can change or drop files. For each file:
- reject any mode other than `100644` and `100755`, naming the path
- recompute the git hash, `sha1(b"blob %d\0" % size + data)`, using `sha256` when the object ID has 64 characters, and raise `GitSourceError` on a mismatch
- join the path with `safe_relpath_join`, write the bytes, and set mode `0o755` or `0o644`

A prototype of this exported all 1,405 real files in under a second with no mismatches.

- [ ] **Step 5: Run the tests**

Run: `python -m pytest -q`
Expected: 73 passed

- [ ] **Step 6: Commit**

```bash
git add src/hermes_skills_backup/gitsource.py tests/conftest.py tests/test_gitsource.py
git commit -m "Read skill files and snapshot IDs from git"
```

---

### Task 2: Build a snapshot folder from a commit

**Files:**
- Create: `src/hermes_skills_backup/tagged.py`
- Modify: `src/hermes_skills_backup/snapshot.py` (`create_snapshot`), `src/hermes_skills_backup/corpus.py` (`build_corpus`, `build_skill_records`), `src/hermes_skills_backup/gitsource.py`
- Test: `tests/test_tagged.py`

**Interfaces:**
- Consumes: Task 1.
- Produces:
  - `snapshot.build_snapshot(profiles: Dict[str, Path], output_dir: Path, snapshot_id: str, created_utc: Optional[str] = None, modified_dates: Optional[Mapping[str, str]] = None, include_corpus: bool = True) -> Path`. This is the copy, manifest and corpus half of `create_snapshot`, which now calls it. `created_utc=None` means now.
  - `corpus.build_corpus(skills_root, source_root_label, generated_at, modified_dates: Optional[Mapping[str, str]] = None)`: uses the date for the skill's `path` when present, otherwise the file time as today
  - `gitsource.skill_modified_dates(repo: Path, commit: str) -> Dict[str, str]`: skill path under `profiles/default/skills` to date, formatted `2026-12-29T14:10:54.000Z`
  - `tagged.snapshot_from_commit(repo: Path, commit: str, output_dir: Path, include_corpus: bool = True) -> Path`: returns `output_dir/<snapshot id>`
- Dates file, read from the commit when present: `initial-skill-dates.json` at the repo root. Rollout step 2 creates it.

```json
{"skills": {"category-a/skill-alpha": {"tree": "<git tree SHA>", "modifiedAt": "2026-07-25T19:54:59.000Z"}}}
```

If a skill folder's current tree SHA equals the recorded one, the skill has not changed since the move, so the recorded date is used. Otherwise the date comes from git. Comparing content instead of commits works however the PR is merged.

- [ ] **Step 1: Write the failing tests**

```python
def test_snapshot_from_commit_verifies(skills_repo, tmp_path):
    snap = tagged.snapshot_from_commit(skills_repo, "HEAD", tmp_path / "out")
    manifest, issues = verify_snapshot(snap)
    assert issues == []
    assert manifest["snapshot_id"] == snap.name
    assert manifest["created_utc"] == "2026-12-29T14:10:54Z"
    assert set(manifest["profiles"]) == {"default", "acme"}
    corpus = json.loads((snap / "skills-corpus.json").read_text())
    assert corpus["generatedAt"] == "2026-12-29T14:10:54Z"

def test_same_commit_gives_identical_files(skills_repo, tmp_path):
    a = tagged.snapshot_from_commit(skills_repo, "HEAD", tmp_path / "a")
    b = tagged.snapshot_from_commit(skills_repo, "HEAD", tmp_path / "b")
    for name in ("MANIFEST.json", "skills-corpus.json", "RESTORE.md"):
        assert (a / name).read_bytes() == (b / name).read_bytes()

def test_only_the_changed_skill_gets_a_new_date(skills_repo):
    path = skills_repo / "profiles/default/skills/category-a/skill-alpha/run.sh"
    path.write_text("echo changed\n")
    commit_all(skills_repo, "edit", "2026-12-30T09:00:00+00:00")
    assert gitsource.skill_modified_dates(skills_repo, "HEAD") == {
        "category-a/skill-alpha": "2026-12-30T09:00:00.000Z",
        "category-a/skill-beta": "2026-12-29T14:10:54.000Z",
    }

def test_recorded_date_applies_until_the_skill_changes(skills_repo):
    base = "profiles/default/skills/category-a"
    trees = {n: git(skills_repo, "rev-parse", f"HEAD:{base}/{n}") for n in ("skill-alpha", "skill-beta")}
    (skills_repo / "initial-skill-dates.json").write_text(json.dumps({"skills": {
        f"category-a/{n}": {"tree": t, "modifiedAt": "2026-07-25T19:54:59.000Z"} for n, t in trees.items()}}))
    (skills_repo / base / "skill-alpha/run.sh").write_text("echo changed\n")
    commit_all(skills_repo, "edit", "2026-12-30T09:00:00+00:00")
    assert gitsource.skill_modified_dates(skills_repo, "HEAD") == {
        "category-a/skill-alpha": "2026-12-30T09:00:00.000Z",
        "category-a/skill-beta": "2026-07-25T19:54:59.000Z",
    }

def test_dates_refuse_a_shallow_clone(skills_repo, tmp_path):
    shallow = tmp_path / "shallow"
    subprocess.run(["git", "clone", "-q", "--depth", "1", f"file://{skills_repo}", str(shallow)], check=True)
    with pytest.raises(gitsource.GitSourceError, match="git fetch --unshallow"):
        gitsource.skill_modified_dates(shallow, "HEAD")
    snap = tagged.snapshot_from_commit(shallow, "HEAD", tmp_path / "out", include_corpus=False)
    assert verify_snapshot(snap)[1] == []
    assert not (snap / "skills-corpus.json").exists()
```

`git(repo, *args) -> str` is a small helper in the test file that returns stripped output.

- [ ] **Step 2: Run them and see them fail**

Run: `python -m pytest tests/test_tagged.py -q`
Expected: collection error, `cannot import name 'tagged'`

- [ ] **Step 3: Extract `build_snapshot`, and add `modified_dates` to the corpus functions**

`create_snapshot` keeps its signature, secrets scan, symlink warnings and errors. Run `python -m pytest tests/test_snapshot.py -q` and expect 14 passed before going on.

- [ ] **Step 4: Implement `skill_modified_dates` and `snapshot_from_commit`**

For skills without a matching recorded tree, use `git log -1 --first-parent --format=%cI <commit> -- <skill folder>`. `--first-parent` gives the date the change reached `main`. On the real corpus this took about 4 seconds for 272 skills, before the dates file removes most of the calls.

`snapshot_from_commit` exports to a temporary folder, then calls `build_snapshot` with the commit's time and dates.

- [ ] **Step 5: Run the tests**

Run: `python -m pytest -q`
Expected: 78 passed

- [ ] **Step 6: Commit**

```bash
git add src tests/test_tagged.py
git commit -m "Build snapshot folders from git commits"
```

---

### Task 3: Accept tags wherever a snapshot ID is accepted

**Files:**
- Modify: `src/hermes_skills_backup/tagged.py`, `gitsource.py`, `restore.py`, `verify.py`, `validate.py`, `publish.py`
- Test: `tests/test_tag_commands.py`

**Interfaces:**
- Consumes: Tasks 1 and 2.
- Produces:
  - `class SnapshotNotFound(GitSourceError)` in `tagged.py`
  - `tagged.open_snapshot(snapshots_dir: Path, snapshot_id: str, include_corpus: bool = True) -> ContextManager[Path]`. An existing folder is used directly and wins over a tag with the same ID. A tag is built in a temporary directory that is removed on exit.
  - `tagged.all_snapshot_ids(snapshots_dir: Path) -> List[str]`: folders and tags, sorted, without duplicates
  - `gitsource.has_untagged_changes(repo: Path) -> bool`: whether `profiles/` differs between the newest snapshot tag and `origin/main` (or `main` if there is no `origin/main`). True if `profiles/` exists there and no tag does.

- [ ] **Step 1: Write the failing tests**

`tagged_repo` is a local fixture: `skills_repo` with HEAD tagged by its snapshot ID. It returns `(repo, snapshot_id)`. `snaps(repo)` returns `["--snapshots-dir", str(repo / "snapshots")]`; that folder does not exist unless a test creates it. Move `FakeS3` from `tests/test_publish.py` and the `git(repo, *args) -> str` helper from `tests/test_tagged.py` into `tests/conftest.py`, so both files can import them.

```python
def test_restore_from_tag(tagged_repo, tmp_path):
    repo, sid = tagged_repo
    target = tmp_path / "home"
    assert restore.main([*snaps(repo), "--snapshot-id", sid, "--target-hermes-home", str(target), "--apply"]) == 0
    assert (target / "skills/category-a/skill-alpha/SKILL.md").is_file()
    assert (target / "profiles/acme/skills/category-b/skill-gamma/SKILL.md").is_file()

def test_verify_and_validate_a_tag(tagged_repo):
    repo, sid = tagged_repo
    assert verify.main([*snaps(repo), "--snapshot-id", sid]) == 0
    assert validate.main([*snaps(repo), "--snapshot-id", sid]) == 0

def test_missing_tag_says_to_fetch(tagged_repo, tmp_path, capsys):
    repo, _ = tagged_repo
    args = [*snaps(repo), "--snapshot-id", "20260101T000000Z-ffffffff"]
    assert restore.main([*args, "--target-hermes-home", str(tmp_path / "home")]) == 1
    assert "git fetch --tags" in capsys.readouterr().err

def test_shallow_clone_restores_but_does_not_publish(tagged_repo, tmp_path, capsys):
    repo, sid = tagged_repo
    (repo / "note").write_text("x")  # a second commit, so depth 1 really is shallow
    commit_all(repo, "note", "2026-12-30T09:00:00+00:00")
    git(repo, "tag", "-f", sid)
    shallow = tmp_path / "shallow"
    git(tmp_path, "clone", "-q", "--depth", "1", "--branch", sid, f"file://{repo}", str(shallow))
    args = [*snaps(shallow), "--snapshot-id", sid]
    assert restore.main([*args, "--target-hermes-home", str(tmp_path / "home")]) == 0
    client = FakeS3()
    assert publish.main(args, client=client) == 1
    assert client.puts == []
    assert "git fetch --unshallow" in capsys.readouterr().err

def test_publish_defaults_to_newest_across_folders_and_tags(tagged_repo, hermes_home):
    repo, sid = tagged_repo
    create_snapshot(hermes_home, repo / "snapshots", snapshot_id="20260725T000000Z-aaaaaaaa")
    client = FakeS3()
    assert publish.main(snaps(repo), client=client) == 0
    assert {p["Metadata"]["snapshot-id"] for p in client.puts} == {sid}

def test_publish_warns_about_untagged_changes(tagged_repo, capsys):
    repo, _ = tagged_repo
    assert publish.main([*snaps(repo), "--dry-run"]) == 0
    assert "not tagged" not in capsys.readouterr().err
    (repo / "profiles/default/skills/category-a/skill-alpha/run.sh").write_text("new\n")
    commit_all(repo, "edit", "2026-12-30T09:00:00+00:00")
    assert publish.main([*snaps(repo), "--dry-run"]) == 0
    assert "not tagged" in capsys.readouterr().err
```

In the shallow test, the moved tag no longer matches its commit's ID. `open_snapshot` must therefore build under the ID that was requested. Add `snapshot_id: Optional[str] = None` to `snapshot_from_commit` for this.

- [ ] **Step 2: Run them and see them fail**

Run: `python -m pytest tests/test_tag_commands.py -q`
Expected: 6 failed

- [ ] **Step 3: Implement, then switch the four commands to `open_snapshot`**

- `restore` and `verify` pass `include_corpus=False`, so they work in shallow clones. `validate` and `publish` pass `True`.
- `publish` uses `all_snapshot_ids` for its default. It warns only when `--snapshot-id` was not given: `! main has skill changes that are not tagged yet, so they are not included. Run git fetch --tags, or check the Tag Snapshot workflow.`
- `publish` turns `GitSourceError` into `PublishError`. The other commands print it and return 1.
- Keep today's behaviour for bad IDs: `../outside` is rejected, and `does-not-exist` returns 1.
- `--all` still means every folder in `--snapshots-dir`.

- [ ] **Step 4: Run the tests**

Run: `python -m pytest -q`
Expected: 84 passed

- [ ] **Step 5: Check a real old snapshot still works**

Run: `hsb-verify --snapshot-id 20261229T141054Z-81ec51e1 && hsb-publish --dry-run`
Expected: `result   : OK (0 issue(s))`, then a plan for `20261229T141054Z-81ec51e1` with 272 skills and no S3 calls

- [ ] **Step 6: Commit**

```bash
git add src tests/test_tag_commands.py
git commit -m "Restore, verify, validate and publish from snapshot tags"
```

---

### Task 4: Check the skills folder before committing

**Files:**
- Modify: `src/hermes_skills_backup/validate.py`, `tagged.py`, `gitsource.py`, `.gitignore`
- Create: `.gitattributes`
- Test: `tests/test_working_tree.py`

**Interfaces:**
- Consumes: `build_snapshot` from Task 2.
- Produces:
  - `hsb-validate --working-tree [--repo DIR]`. `--repo` defaults to the current directory. Exactly one of `--snapshot-id`, `--all` and `--working-tree` is required.
  - `tagged.snapshot_from_working_tree(repo: Path, output_dir: Path) -> Path`
  - `gitsource.working_tree_files(repo: Path) -> List[str]`: tracked and new files under `profiles/` that exist on disk
  - `gitsource.ignored_skill_files(repo: Path) -> List[str]`: files under `profiles/` that git ignores, except `.DS_Store`, `*.pyc` and anything in `__pycache__`

- [ ] **Step 1: Write the failing tests**

```python
ARGS = lambda repo: ["--working-tree", "--repo", str(repo)]
SKILL = "profiles/default/skills/category-a/skill-alpha"

def test_uncommitted_skill_is_checked(skills_repo, capsys):
    assert validate.main(ARGS(skills_repo)) == 0
    new = skills_repo / "profiles/default/skills/category-a/broken"
    new.mkdir()
    (new / "SKILL.md").write_text("# no frontmatter\n")
    assert validate.main(ARGS(skills_repo)) == 1
    assert "category-a/broken/SKILL.md" in capsys.readouterr().err

def test_deleted_file_is_not_an_error(skills_repo):
    (skills_repo / SKILL / "run.sh").unlink()
    assert validate.main(ARGS(skills_repo)) == 0

def test_ignored_file_is_named(skills_repo, capsys):
    (skills_repo / ".gitignore").write_text(".coverage\n.DS_Store\n")
    (skills_repo / SKILL / ".coverage").write_text("x")
    (skills_repo / SKILL / ".DS_Store").write_text("x")
    assert validate.main(ARGS(skills_repo)) == 0
    err = capsys.readouterr().err
    assert f"{SKILL}/.coverage" in err and "git ignores" in err
    assert ".DS_Store" not in err

def test_symlink_is_rejected(skills_repo, capsys):
    (skills_repo / SKILL / "link").symlink_to("/etc/hosts")
    assert validate.main(ARGS(skills_repo)) == 1
    assert f"{SKILL}/link" in capsys.readouterr().err

def test_missing_profiles_folder(skills_repo, capsys):
    shutil.rmtree(skills_repo / "profiles")
    assert validate.main(ARGS(skills_repo)) == 1
    assert "no profiles/ folder" in capsys.readouterr().err
```

- [ ] **Step 2: Run them and see them fail**

Run: `python -m pytest tests/test_working_tree.py -q`
Expected: 5 failed, `unrecognized arguments: --working-tree`

- [ ] **Step 3: Implement**

Get files from `git ls-files -z --cached --others --exclude-standard -- profiles/` and ignored files from `git ls-files -z --others --ignored --exclude-standard -- profiles/`. Copy the files to a temporary folder and call `build_snapshot` with the ID `<current UTC time>-00000000`. Skill dates are not needed here.

- [ ] **Step 4: Update the git settings files**

`.gitattributes`:

```text
# Keep skill files exactly as written, so every snapshot tag is exact.
profiles/** -text
```

In `.gitignore`, change `build/` to `/build/` and `dist/` to `/dist/`.

Run: `git check-ignore --no-index profiles/default/skills/x/build/a.md profiles/default/skills/x/dist/a.md; echo $?`
Expected: only `1`, meaning neither path is ignored

- [ ] **Step 5: Run the tests**

Run: `python -m pytest -q`
Expected: 89 passed

- [ ] **Step 6: Commit**

```bash
git add .gitattributes .gitignore src tests/test_working_tree.py
git commit -m "Validate the skills folder before committing"
```

---

### Task 5: Export a tag, and stop writing to `snapshots/` by default

**Files:**
- Modify: `src/hermes_skills_backup/snapshot.py` (`main`)
- Test: `tests/test_cli.py`

**Interfaces:**
- Consumes: `open_snapshot` from Task 3.
- Produces: `hsb-snapshot --from-tag ID --output-dir DIR`. `--output-dir` is now required. `--from-tag` cannot be combined with `--hermes-home` or `--snapshot-id`, and takes `--repo DIR` (default: current directory).

- [ ] **Step 1: Write the failing tests**

```python
def test_snapshot_requires_output_dir(hermes_home, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # the old default would write into this repo's snapshots/
    with pytest.raises(SystemExit) as exc:
        snapshot_mod.main(["--hermes-home", str(hermes_home)])
    assert exc.value.code == 2

def test_export_tag_as_standalone_folder(skills_repo, tmp_path):
    sid = gitsource.snapshot_id_for_commit(skills_repo, "HEAD")
    subprocess.run(["git", "-C", str(skills_repo), "tag", sid], check=True)
    out = tmp_path / "export"
    args = ["--from-tag", sid, "--repo", str(skills_repo), "--output-dir", str(out)]
    assert snapshot_mod.main(args) == 0
    assert verify_mod.main(["--snapshots-dir", str(out), "--snapshot-id", sid]) == 0
    assert (out / sid / "skills-corpus.json").is_file()
    assert snapshot_mod.main(args) == 1  # never overwrites
```

- [ ] **Step 2: Run them and see them fail**

Run: `python -m pytest tests/test_cli.py -q`
Expected: 2 failed, 5 passed

- [ ] **Step 3: Implement, and print the same summary as a normal snapshot**

- [ ] **Step 4: Run the tests**

Run: `python -m pytest -q`
Expected: 91 passed

- [ ] **Step 5: Commit**

```bash
git add src/hermes_skills_backup/snapshot.py tests/test_cli.py
git commit -m "Export snapshot tags and require an output folder"
```

---

### Task 6: `hsb-tag`

**Files:**
- Create: `src/hermes_skills_backup/tag.py`
- Modify: `pyproject.toml` (`hsb-tag = "hermes_skills_backup.tag:main"`)
- Test: `tests/test_tag.py`

**Interfaces:**
- Consumes: `snapshot_from_commit`, `snapshot_id_for_commit`, and `validate_snapshot` and `has_errors` from `checks.py`.
- Produces: `hsb-tag [--commit REF] [--repo DIR]`, defaulting to `HEAD` and the current directory. It builds and validates the commit, then creates an annotated tag locally. Stdout contains only the snapshot ID; everything else goes to stderr. It never pushes.

- [ ] **Step 1: Write the failing tests**

```python
def test_tags_the_commit_and_prints_only_the_id(skills_repo, capsys):
    sha = gitsource.resolve_commit(skills_repo, "HEAD")
    assert tag.main(["--repo", str(skills_repo)]) == 0
    sid = f"20261229T141054Z-{sha[:8]}"
    assert capsys.readouterr().out == f"{sid}\n"
    assert gitsource.resolve_commit(skills_repo, f"refs/tags/{sid}") == sha

def test_running_twice_is_harmless(skills_repo, capsys):
    assert tag.main(["--repo", str(skills_repo)]) == 0
    first = capsys.readouterr().out
    assert tag.main(["--repo", str(skills_repo)]) == 0
    assert capsys.readouterr().out == first
    assert len(gitsource.list_snapshot_tags(skills_repo)) == 1

def test_invalid_skills_are_not_tagged(skills_repo, capsys):
    (skills_repo / "profiles/default/skills/category-a/skill-alpha/SKILL.md").write_text("# broken\n")
    commit_all(skills_repo, "break", "2026-12-30T09:00:00+00:00")
    assert tag.main(["--repo", str(skills_repo)]) == 1
    captured = capsys.readouterr()
    assert captured.out == "" and "skill-alpha/SKILL.md" in captured.err
    assert gitsource.list_snapshot_tags(skills_repo) == []
```

- [ ] **Step 2: Run them and see them fail**

Run: `python -m pytest tests/test_tag.py -q`
Expected: collection error, `cannot import name 'tag'`

- [ ] **Step 3: Implement `tag.py`**

Validation errors block the tag. Secret-scan warnings are printed but do not block, the same as `hsb-validate`. Tag message: `Snapshot <id>: <n> skills`.

- [ ] **Step 4: Run the tests**

Run: `python -m pytest -q`
Expected: 94 passed

- [ ] **Step 5: Commit**

```bash
git add src/hermes_skills_backup/tag.py pyproject.toml tests/test_tag.py
git commit -m "Add hsb-tag to validate and tag a snapshot"
```

---

### Task 7: CI

**Files:**
- Create: `.github/workflows/tag-snapshot.yml`
- Modify: `.github/workflows/validate-approved-pr.yml`, `pyproject.toml` (remove `hsb-pr-delta`)
- Delete: `.github/workflows/publish-skill-delta.yml`, `src/hermes_skills_backup/pr_delta.py`, `tests/test_pr_delta.py`

**Interfaces:**
- Consumes: `hsb-validate --working-tree` and `hsb-tag`.
- Produces: job names `test`, `snapshots-frozen`, `validate-skills`, `audit-all-snapshots`, `audit-newest-tag` and `tag-snapshot`. Task 8 documents them.

Keep the pinned `actions/checkout` and `actions/setup-python` SHAs already in the repo. Every job keeps `persist-credentials: false` except `tag-snapshot`, which pushes.

- [ ] **Step 1: Remove the delta comment**

```bash
git rm .github/workflows/publish-skill-delta.yml src/hermes_skills_backup/pr_delta.py tests/test_pr_delta.py
```

Remove its line from `pyproject.toml`. Run `python -m pytest -q` and expect 89 passed, because its 5 tests are gone.

- [ ] **Step 2: Replace `detect-changed-snapshots` and `validate-changed-snapshots`**

Both new jobs run only on `pull_request`, check out the PR head with `fetch-depth: 0`, and set `BASE_SHA` and `HEAD_SHA` from the event as the current jobs do.

`snapshots-frozen`:

```bash
if ! git diff --quiet "$BASE_SHA...$HEAD_SHA" -- snapshots/; then
  echo "::error::snapshots/ is frozen. Edit skills in profiles/ instead."
  exit 1
fi
```

`validate-skills`, after installing the package:

```bash
if [ ! -d profiles ] && ! git cat-file -e "$BASE_SHA:profiles" 2>/dev/null; then
  echo "The profiles/ folder does not exist yet; nothing to validate."
  exit 0
fi
hsb-validate --working-tree
```

The second condition means a PR that deletes `profiles/` fails instead of passing.

- [ ] **Step 3: Add `audit-newest-tag`**

Same triggers as `audit-all-snapshots` (weekly and manual), with `fetch-depth: 0` and without `continue-on-error`, so a failure is visible:

```bash
newest="$(git tag --list '20*Z-*' | sort | tail -1)"
[ -n "$newest" ] || { echo "No snapshot tags yet."; exit 0; }
hsb-validate --snapshot-id "$newest"
```

- [ ] **Step 4: Create `tag-snapshot.yml`**

```yaml
name: Tag Snapshot

# After a merge that changes skills, validate the merged result and tag it.
# The tag is the snapshot. There is no concurrency group on purpose: GitHub can
# cancel queued runs in a group, which would skip a tag.
on:
  push:
    branches: [main]
    paths: ["profiles/**"]
  workflow_dispatch:
    inputs:
      commit:
        description: Full SHA of a commit on main to tag
        required: true
        type: string

permissions:
  contents: write

jobs:
  tag-snapshot:
    runs-on: ubuntu-latest
    env:
      COMMIT: ${{ inputs.commit || github.sha }}
      GIT_COMMITTER_NAME: github-actions[bot]
      GIT_COMMITTER_EMAIL: 41898282+github-actions[bot]@users.noreply.github.com
    steps:
      - name: Checkout main with full history
        uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683 # v4.2.2
        with:
          ref: main
          fetch-depth: 0

      - name: Set up Python
        uses: actions/setup-python@0b93645e9fea7318ecaed2b359559ac225c90a2b # v5.3.0
        with:
          python-version: "3.11"

      - name: Install package
        run: python -m pip install -e .

      - name: Validate, tag and push
        run: |
          set -euo pipefail
          [[ "$COMMIT" =~ ^[0-9a-f]{40}$ ]] || { echo "::error::Not a full commit SHA"; exit 1; }
          git merge-base --is-ancestor "$COMMIT" origin/main \
            || { echo "::error::$COMMIT is not on main"; exit 1; }
          id="$(hsb-tag --commit "$COMMIT")"
          git push origin "refs/tags/$id"
          git ls-remote --exit-code origin "refs/tags/$id"
```

- [ ] **Step 5: Check both files parse, and that nothing still refers to the old jobs**

```bash
python -c "import yaml,glob; [print(f, list(yaml.safe_load(open(f))['jobs'])) for f in sorted(glob.glob('.github/workflows/*.yml'))]"
grep -rn "pr_delta\|pr-delta\|detect-changed-snapshots" .github src tests pyproject.toml
```

Expected: `tag-snapshot.yml ['tag-snapshot']`, then `validate-approved-pr.yml` with the other five jobs. The `grep` prints nothing.

- [ ] **Step 6: Commit**

```bash
git add -A .github src tests pyproject.toml
git commit -m "Tag snapshots after merge and freeze the snapshots folder"
```

---

### Task 8: Docs, version and a full rehearsal

**Files:**
- Modify: `README.md`, `docs/branch-protection.md`, `pyproject.toml`, `src/hermes_skills_backup/__init__.py`, `uv.lock`

- [ ] **Step 1: Update `README.md`**

- Introduction and layout: the skills live in `profiles/`, a snapshot is a git tag, and `snapshots/` holds older, frozen snapshots.
- Command list: `hsb-tag` replaces `hsb-pr-delta`, so there are still six.
- "Create a snapshot": show `--output-dir` as required, and add `--from-tag`.
- "Update skills and publish to S3": replace steps 1 to 4 with the workflow in the spec's "Updating a skill" section, using `hsb-validate --working-tree`. Before publishing, run `git fetch --tags`.
- "Restore": `--snapshot-id` takes a tag or an old folder.
- Delete "Pull-request delta summary".
- Say near the top that `profiles/` arrives in the next PR, and that skill updates wait until then. Step 2 of the rollout removes this note.

- [ ] **Step 2: Update `docs/branch-protection.md`**

Replace the delta comment paragraph and use the new job names. Required checks: `test`, `snapshots-frozen` and `validate-skills`. Add a section on protecting tags: a tag ruleset for `20*Z-*` that restricts updates and deletions but not creation, because CI creates tags.

- [ ] **Step 3: Bump the version to `0.3.0`**

Change `pyproject.toml` and `__init__.py`, then run `uv lock`. The `uv.lock` diff should contain only this package's version.

- [ ] **Step 4: Rehearse with the real corpus**

In a local clone in a scratch directory, never in this checkout, install the branch and run:

```bash
OLD=20261229T141054Z-81ec51e1
cp -pR "snapshots/$OLD/profiles" .
git add -A profiles && git commit -qm "Rehearse the move"
hsb-validate --working-tree
ID="$(hsb-tag)"
hsb-snapshot --from-tag "$ID" --output-dir ../export
python - "$OLD" "../export/$ID" <<'EOF'
import json, sys
old = json.load(open(f"snapshots/{sys.argv[1]}/MANIFEST.json"))["profiles"]
new = json.load(open(f"{sys.argv[2]}/MANIFEST.json"))["profiles"]
assert old == new
print("identical:", new["default"]["file_count"], "files")
EOF
hsb-restore --snapshot-id "$ID" --target-hermes-home ../home --apply
hsb-publish --snapshot-id "$ID" --dry-run
```

Expected: validation reports 0 errors, then `identical: 1405 files`, a restore of 1,405 files, and a dry-run plan for `$ID` with 272 skills and no S3 calls.

Then edit one skill in the same clone and commit it. `git diff --stat HEAD~1` must list only that skill's files.

- [ ] **Step 5: Run the full test suite**

Run: `python -m pytest -q`
Expected: 89 passed

- [ ] **Step 6: Commit and open the PR**

```bash
git add README.md docs pyproject.toml uv.lock src/hermes_skills_backup/__init__.py
git commit -m "Document tag-based snapshots"
```

The PR includes the spec and this plan. Its description must say that skill updates pause until the move PR merges, and that the tag workflow has not run for real yet.

- [ ] **Step 7: Check CI on the PR**

`test`, `snapshots-frozen` and `validate-skills` should pass, with `validate-skills` reporting that `profiles/` does not exist yet. The PR should list no files under `snapshots/`.

---

## After this PR merges

- **Check the tag workflow starts:** run it by hand with the latest `main` SHA. It should fail with "no profiles/ folder". That proves the workflow loads, unlike the old one, but not that it can push a tag. The move PR is the first real test of pushing.
- **Owner only:** add the tag ruleset and protect `main`, as described in `docs/branch-protection.md`.
