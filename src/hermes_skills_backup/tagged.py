"""
Turn git commits into ordinary snapshot folders.

The rest of the package works on snapshot folders, so a commit is written out as
one in a temporary directory instead of teaching every command about git.
"""
from __future__ import annotations

import shutil
import tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterator, List, Optional

from hermes_skills_backup import gitsource
from hermes_skills_backup.common import (
    PROFILES_DIRNAME,
    SKILLS_DIRNAME,
    SNAPSHOT_ID_RE,
    PathSafetyError,
    list_snapshot_ids,
    safe_relpath_join,
)
from hermes_skills_backup.snapshot import build_snapshot


class SnapshotNotFound(gitsource.GitSourceError):
    """No folder or tag has the requested snapshot ID."""


def _profiles_in(root: Path) -> Dict[str, Path]:
    return {
        entry.name: entry / SKILLS_DIRNAME
        for entry in sorted((root / PROFILES_DIRNAME).iterdir())
        if (entry / SKILLS_DIRNAME).is_dir()
    }


def snapshot_from_commit(
    repo: Path,
    commit: str,
    output_dir: Path,
    include_corpus: bool = True,
    snapshot_id: Optional[str] = None,
) -> Path:
    """
    Build output_dir/<snapshot id> from *commit* and return its path. The same
    commit always gives identical files. Leaving out the corpus avoids needing
    the full git history, so it also works in a shallow clone.
    """
    sha = gitsource.resolve_commit(repo, commit)
    with tempfile.TemporaryDirectory(prefix="hsb-commit-") as tmp:
        gitsource.export_profiles(repo, sha, Path(tmp))
        return build_snapshot(
            _profiles_in(Path(tmp)),
            output_dir,
            snapshot_id or gitsource.snapshot_id_for_commit(repo, sha),
            created_utc=f"{gitsource.commit_time(repo, sha):%Y-%m-%dT%H:%M:%SZ}",
            modified_dates=gitsource.skill_modified_dates(repo, sha) if include_corpus else None,
            include_corpus=include_corpus,
        )


def snapshot_from_tag(repo: Path, snapshot_id: str, output_dir: Path, include_corpus: bool = True) -> Path:
    if not gitsource.has_snapshot_tag(repo, snapshot_id):
        raise SnapshotNotFound(
            f"Snapshot not found: {snapshot_id}. If its tag is on GitHub, run git fetch --tags first."
        )
    return snapshot_from_commit(repo, f"refs/tags/{snapshot_id}", output_dir, include_corpus, snapshot_id)


def snapshot_from_working_tree(repo: Path, output_dir: Path) -> Path:
    """Build a throwaway snapshot of profiles/ as it is on disk, for checking before a commit."""
    with tempfile.TemporaryDirectory(prefix="hsb-working-tree-") as tmp:
        for path in gitsource.working_tree_files(repo):
            target = Path(tmp) / path
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(repo / path, target)
        snapshot_id = f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}-00000000"
        return build_snapshot(_profiles_in(Path(tmp)), output_dir, snapshot_id)


@contextmanager
def open_snapshot(snapshots_dir: Path, snapshot_id: str, include_corpus: bool = True) -> Iterator[Path]:
    """
    Yield the folder of a snapshot. A folder in *snapshots_dir* is used as it
    is; otherwise the tag is built in a temporary directory, removed on exit.
    """
    try:
        folder = safe_relpath_join(snapshots_dir, snapshot_id)
    except PathSafetyError as exc:
        raise SnapshotNotFound(str(exc)) from exc
    if folder.is_dir():
        yield folder
        return

    repo = gitsource.find_repo(snapshots_dir)
    if repo is None or not SNAPSHOT_ID_RE.match(snapshot_id):
        raise SnapshotNotFound(f"Snapshot not found: {folder}")
    with tempfile.TemporaryDirectory(prefix="hsb-snapshot-") as tmp:
        yield snapshot_from_tag(repo, snapshot_id, Path(tmp), include_corpus)


def all_snapshot_ids(snapshots_dir: Path) -> List[str]:
    """IDs of every snapshot folder and tag, oldest first."""
    repo = gitsource.find_repo(snapshots_dir)
    tags = gitsource.list_snapshot_tags(repo) if repo else []
    return sorted({*list_snapshot_ids(snapshots_dir), *tags})
