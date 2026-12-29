"""
Read skills and snapshot IDs straight from git.

A snapshot is a git tag on a commit that contains profiles/. Files are read
from git objects rather than with `git archive` or a checkout, because
.gitattributes rules can change or drop files in both. Every file is checked
against the hash git holds for it.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Optional

from hermes_skills_backup.common import (
    DEFAULT_PROFILE,
    PROFILES_DIRNAME,
    SNAPSHOT_ID_RE,
    PathSafetyError,
    profile_skills_rel_path,
    safe_relpath_join,
)

INITIAL_DATES_FILENAME = "initial-skill-dates.json"

_FILE_MODES = {"100644": 0o644, "100755": 0o755}
_REGULAR_FILES_ONLY = "Only regular files are allowed in profiles/, not symlinks or nested git repos"


class GitSourceError(RuntimeError):
    """An expected failure reading from git, with a message for the user."""


def _git(repo: Path, *args: str, stdin: Optional[bytes] = None) -> bytes:
    try:
        # A personal log.showSignature setting would add lines to parsed output.
        command = ["git", "--literal-pathspecs", "-C", str(repo), "-c", "log.showSignature=false", *args]
        result = subprocess.run(command, input=stdin, capture_output=True)
    except FileNotFoundError as exc:
        raise GitSourceError("git is not installed or not on PATH") from exc
    if result.returncode != 0:
        detail = result.stderr.decode("utf-8", "replace").strip()
        raise GitSourceError(f"git {args[0]} failed: {detail}")
    return result.stdout


def _git_text(repo: Path, *args: str) -> str:
    return _git(repo, *args).decode("utf-8").strip()


def _decode_path(raw: bytes) -> str:
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise GitSourceError(f"File name is not valid UTF-8: {raw!r}") from exc


def _reject_unportable_names(paths: Iterable[str]) -> None:
    """Reject names that would lose or rename a file when restored on macOS or Windows."""
    seen: Dict[str, str] = {}
    for path in paths:
        if "\\" in path:
            raise GitSourceError(f"File names cannot contain a backslash: {path}")
        parts = path.split("/")
        for end in range(1, len(parts) + 1):
            prefix = "/".join(parts[:end])
            other = seen.setdefault(prefix.casefold(), prefix)
            if other != prefix:
                raise GitSourceError(f"Names differ only by case: {other} and {prefix}")


def find_repo(path: Path) -> Optional[Path]:
    """Top level of the git repo holding *path* (or its nearest existing parent), else None."""
    path = path.expanduser().resolve()
    while not path.is_dir():
        path = path.parent
    try:
        return Path(_git_text(path, "rev-parse", "--show-toplevel"))
    except GitSourceError:
        return None


def resolve_commit(repo: Path, ref: str) -> str:
    """Full SHA of the commit *ref* points at."""
    return _git_text(repo, "rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}")


def commit_time(repo: Path, commit: str) -> datetime:
    sha = resolve_commit(repo, commit)
    return datetime.fromtimestamp(int(_git_text(repo, "show", "-s", "--format=%ct", sha)), tz=timezone.utc)


def snapshot_id_for_commit(repo: Path, commit: str) -> str:
    """Commit time (UTC) plus the start of its SHA, so the same commit always gets the same ID."""
    sha = resolve_commit(repo, commit)
    return f"{commit_time(repo, sha):%Y%m%dT%H%M%SZ}-{sha[:8]}"


def list_snapshot_tags(repo: Path) -> List[str]:
    """Snapshot tags, oldest first. Other tags are ignored."""
    return sorted(t for t in _git_text(repo, "tag", "--list").splitlines() if SNAPSHOT_ID_RE.match(t))


def _ref_exists(repo: Path, ref: str) -> bool:
    return bool(_git_text(repo, "for-each-ref", "--format=%(refname)", ref))


def has_snapshot_tag(repo: Path, snapshot_id: str) -> bool:
    return bool(SNAPSHOT_ID_RE.match(snapshot_id)) and _ref_exists(repo, f"refs/tags/{snapshot_id}")


def create_tag(repo: Path, name: str, commit: str, message: str) -> None:
    """Create a local annotated tag. Fails if the tag already exists."""
    _git(repo, "tag", "--annotate", "--message", message, name, commit)


def has_untagged_changes(repo: Path) -> bool:
    """Whether main has skills that differ from the newest snapshot tag."""
    main = next((r for r in ("refs/remotes/origin/main", "refs/heads/main") if _ref_exists(repo, r)), None)
    if main is None:
        return False
    tags = list_snapshot_tags(repo)
    if not tags:
        return bool(_git(repo, "ls-tree", main, "--", PROFILES_DIRNAME))
    return bool(_git(repo, "diff", "--name-only", f"refs/tags/{tags[-1]}", main, "--", f"{PROFILES_DIRNAME}/"))


def export_profiles(repo: Path, commit: str, dest: Path) -> int:
    """Write the commit's profiles/ under *dest*, byte for byte. Returns the file count."""
    sha = resolve_commit(repo, commit)
    entries = []
    for line in _git(repo, "ls-tree", "-r", "-z", "--full-tree", sha, "--", f"{PROFILES_DIRNAME}/").split(b"\0"):
        if not line:
            continue
        meta, raw_path = line.split(b"\t", 1)
        mode, _kind, blob = meta.decode("ascii").split()
        path = _decode_path(raw_path)
        if mode not in _FILE_MODES:
            raise GitSourceError(f"{_REGULAR_FILES_ONLY}: {path}")
        entries.append((mode, blob, path))
    if not entries:
        raise GitSourceError(f"Commit {sha[:12]} has no profiles/ folder")
    _reject_unportable_names(path for _, _, path in entries)

    # One batch call instead of one process per file.
    out = _git(repo, "cat-file", "--batch", stdin="".join(f"{blob}\n" for _, blob, _ in entries).encode("ascii"))
    pos = 0
    for mode, blob, path in entries:
        header_end = out.index(b"\n", pos)
        header = out[pos:header_end].split()
        if len(header) != 3:
            raise GitSourceError(f"git could not read {path}: {out[pos:header_end].decode('utf-8', 'replace')}")
        size = int(header[2])
        start = header_end + 1
        data = out[start:start + size]
        pos = start + size + 1  # a newline follows each object

        algorithm = "sha256" if len(blob) == 64 else "sha1"
        if hashlib.new(algorithm, b"blob %d\0" % size + data).hexdigest() != blob:
            raise GitSourceError(f"Contents do not match the hash git recorded: {path}")
        try:
            target = safe_relpath_join(dest, path)
        except PathSafetyError as exc:
            raise GitSourceError(str(exc)) from exc
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        target.chmod(_FILE_MODES[mode])
    return len(entries)


def _parse_recorded_dates(raw: bytes) -> Dict[str, Dict[str, str]]:
    try:
        skills = dict(json.loads(raw)["skills"])
    except (ValueError, KeyError, TypeError) as exc:
        raise GitSourceError(f"{INITIAL_DATES_FILENAME} is not valid: {exc!r}") from exc
    for skill, entry in skills.items():
        if not isinstance(entry, dict) or not all(isinstance(entry.get(k), str) for k in ("tree", "modifiedAt")):
            raise GitSourceError(f'{INITIAL_DATES_FILENAME}: {skill} needs "tree" and "modifiedAt"')
    return skills


def _recorded_dates(repo: Path, sha: str) -> Dict[str, Dict[str, str]]:
    """Dates of skills from before they moved into profiles/, or {} if the commit has no such file."""
    if not _git(repo, "ls-tree", sha, "--", INITIAL_DATES_FILENAME):
        return {}
    return _parse_recorded_dates(_git(repo, "show", f"{sha}:{INITIAL_DATES_FILENAME}"))


def check_working_tree_dates(repo: Path) -> None:
    """Raise if the dates file on disk would stop the merged commit from being tagged."""
    path = repo / INITIAL_DATES_FILENAME
    if path.is_file():
        _parse_recorded_dates(path.read_bytes())


def skill_modified_dates(repo: Path, commit: str) -> Dict[str, str]:
    """
    When each default-profile skill last changed, keyed by skill path.

    A skill whose folder still has the tree hash recorded in
    initial-skill-dates.json is unchanged since the move, so it keeps the
    recorded date. Otherwise it is the date the last change reached the branch.
    """
    if _git_text(repo, "rev-parse", "--is-shallow-repository") == "true":
        raise GitSourceError(
            "Skill dates need the full git history, but this is a shallow clone. Run git fetch --unshallow."
        )
    sha = resolve_commit(repo, commit)
    root = profile_skills_rel_path(DEFAULT_PROFILE)
    trees: Dict[str, str] = {}
    skills = []
    for line in _git(repo, "ls-tree", "-r", "-t", "-z", "--full-tree", sha, "--", f"{root}/").split(b"\0"):
        if not line:
            continue
        meta, raw_path = line.split(b"\t", 1)
        _mode, kind, obj = meta.decode("ascii").split()
        path = _decode_path(raw_path)
        if kind == "tree":
            trees[path] = obj
        elif path.endswith("/SKILL.md") and path.startswith(f"{root}/"):
            skills.append(path[len(root) + 1:-len("/SKILL.md")])

    recorded = _recorded_dates(repo, sha)
    dates = {}
    for skill in skills:
        known = recorded.get(skill)
        if known and known["tree"] == trees[f"{root}/{skill}"]:
            dates[skill] = known["modifiedAt"]
            continue
        changed = int(_git_text(repo, "log", "-1", "--first-parent", "--format=%ct", sha, "--", f"{root}/{skill}"))
        dates[skill] = f"{datetime.fromtimestamp(changed, tz=timezone.utc):%Y-%m-%dT%H:%M:%S}.000Z"
    return dates


def _ls_files(repo: Path, *args: str) -> List[str]:
    out = _git(repo, "ls-files", "-z", "--exclude-standard", *args, "--", f"{PROFILES_DIRNAME}/")
    return sorted({_decode_path(p) for p in out.split(b"\0") if p})


def working_tree_files(repo: Path) -> List[str]:
    """Tracked and new files under profiles/ that exist on disk: what a commit would contain."""
    files = [
        p for p in _ls_files(repo, "--cached", "--others")
        if (repo / p).exists() or (repo / p).is_symlink()
    ]
    if not files:
        raise GitSourceError(f"There is no profiles/ folder with files in {repo}")
    for path in files:
        if (repo / path).is_symlink() or not (repo / path).is_file():
            raise GitSourceError(f"{_REGULAR_FILES_ONLY}: {path}")
    _reject_unportable_names(files)
    return files


def ignored_skill_files(repo: Path) -> List[str]:
    """Files under profiles/ that git ignores, apart from the usual junk."""
    return [
        p for p in _ls_files(repo, "--others", "--ignored")
        if not p.endswith((".DS_Store", ".pyc")) and "__pycache__" not in p.split("/")
    ]
