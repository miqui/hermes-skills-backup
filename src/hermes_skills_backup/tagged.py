"""
Turn git commits into ordinary snapshot folders.

The rest of the package works on snapshot folders, so a commit is written out as
one in a temporary directory instead of teaching every command about git.
"""
from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Dict, Optional

from hermes_skills_backup import gitsource
from hermes_skills_backup.common import PROFILES_DIRNAME, SKILLS_DIRNAME
from hermes_skills_backup.snapshot import build_snapshot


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
