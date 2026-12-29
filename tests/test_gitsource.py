"""Tests for reading skills and snapshot IDs from git."""
from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest
from conftest import commit_all, git

from hermes_skills_backup import gitsource

ALPHA = "profiles/default/skills/category-a/skill-alpha"


def test_snapshot_id_comes_from_commit_time_and_sha(skills_repo: Path) -> None:
    sha = gitsource.resolve_commit(skills_repo, "HEAD")
    assert gitsource.snapshot_id_for_commit(skills_repo, sha) == f"20261229T141054Z-{sha[:8]}"


def test_snapshot_id_converts_to_utc(skills_repo: Path) -> None:
    (skills_repo / "note").write_text("x")
    sha = commit_all(skills_repo, "tz", "2026-12-30T01:00:00+02:00")
    assert gitsource.snapshot_id_for_commit(skills_repo, sha).startswith("20261229T230000Z-")


def test_list_snapshot_tags_ignores_other_tags(skills_repo: Path) -> None:
    for name in ("v1.0", "20261229T141054Z-bbbbbbbb", "20261228T000000Z-aaaaaaaa"):
        git(skills_repo, "tag", name)
    assert gitsource.list_snapshot_tags(skills_repo) == [
        "20261228T000000Z-aaaaaaaa", "20261229T141054Z-bbbbbbbb",
    ]


def test_export_is_exact(skills_repo: Path, tmp_path: Path) -> None:
    name = "notes é 1.md"
    alpha = skills_repo / ALPHA
    (alpha / name).write_bytes(b"a\r\nb\n")
    (alpha / ".gitattributes").write_text("*.md text eol=lf export-ignore\n")
    # Store the CRLF bytes unchanged, so any conversion on export shows up.
    blob = git(skills_repo, "hash-object", "-w", "--no-filters", str(alpha / name))
    git(skills_repo, "add", "-A")
    git(skills_repo, "update-index", "--cacheinfo", f"100644,{blob},{ALPHA}/{name}")
    git(skills_repo, "commit", "-q", "-m", "bytes")

    count = gitsource.export_profiles(skills_repo, "HEAD", tmp_path / "out")

    out = tmp_path / "out" / ALPHA
    assert (out / name).read_bytes() == b"a\r\nb\n"
    assert os.access(out / "run.sh", os.X_OK)
    assert not os.access(out / "SKILL.md", os.X_OK)
    assert count == sum(1 for p in (tmp_path / "out").rglob("*") if p.is_file()) == 6


def test_export_rejects_symlinks(skills_repo: Path, tmp_path: Path) -> None:
    (skills_repo / ALPHA / "link").symlink_to("/etc/hosts")
    commit_all(skills_repo, "link", "2026-12-29T15:00:00+00:00")
    with pytest.raises(gitsource.GitSourceError, match="skill-alpha/link"):
        gitsource.export_profiles(skills_repo, "HEAD", tmp_path / "out")


def test_export_without_profiles_folder(skills_repo: Path, tmp_path: Path) -> None:
    shutil.rmtree(skills_repo / "profiles")
    (skills_repo / "README").write_text("x")
    commit_all(skills_repo, "gone", "2026-12-29T15:00:00+00:00")
    with pytest.raises(gitsource.GitSourceError, match="no profiles/ folder"):
        gitsource.export_profiles(skills_repo, "HEAD", tmp_path / "out")


def test_find_repo(skills_repo: Path, tmp_path: Path) -> None:
    assert gitsource.find_repo(skills_repo / "snapshots" / "missing") == skills_repo.resolve()
    assert gitsource.find_repo(tmp_path / "missing" / "dir") is None
