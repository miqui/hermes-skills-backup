"""
Read skills and snapshot IDs straight from git.

A snapshot is a git tag on a commit that contains profiles/. Files are read
from git objects rather than with `git archive` or a checkout, because
.gitattributes rules can change or drop files in both. Every file is checked
against the hash git holds for it.
"""
from __future__ import annotations

import hashlib
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from hermes_skills_backup.common import (
    PROFILES_DIRNAME,
    SNAPSHOT_ID_RE,
    PathSafetyError,
    safe_relpath_join,
)

_FILE_MODES = {"100644": 0o644, "100755": 0o755}


class GitSourceError(RuntimeError):
    """An expected failure reading from git, with a message for the user."""


def _git(repo: Path, *args: str, stdin: Optional[bytes] = None) -> bytes:
    try:
        result = subprocess.run(["git", "-C", str(repo), *args], input=stdin, capture_output=True)
    except FileNotFoundError as exc:
        raise GitSourceError("git is not installed or not on PATH") from exc
    if result.returncode != 0:
        detail = result.stderr.decode("utf-8", "replace").strip()
        raise GitSourceError(f"git {args[0]} failed: {detail}")
    return result.stdout


def _git_text(repo: Path, *args: str) -> str:
    return _git(repo, *args).decode("utf-8").strip()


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


def export_profiles(repo: Path, commit: str, dest: Path) -> int:
    """Write the commit's profiles/ under *dest*, byte for byte. Returns the file count."""
    sha = resolve_commit(repo, commit)
    entries = []
    for line in _git(repo, "ls-tree", "-r", "-z", "--full-tree", sha, "--", f"{PROFILES_DIRNAME}/").split(b"\0"):
        if not line:
            continue
        meta, raw_path = line.split(b"\t", 1)
        mode, _kind, blob = meta.decode("ascii").split()
        path = raw_path.decode("utf-8")
        if mode not in _FILE_MODES:
            raise GitSourceError(f"Only regular files are allowed in profiles/, not symlinks or submodules: {path}")
        entries.append((mode, blob, path))
    if not entries:
        raise GitSourceError(f"Commit {sha[:12]} has no profiles/ folder")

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
