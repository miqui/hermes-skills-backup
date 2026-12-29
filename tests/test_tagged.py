"""Tests for building snapshot folders from git commits."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import commit_all, git

from hermes_skills_backup import gitsource, tagged
from hermes_skills_backup.checks import verify_snapshot

CATEGORY = "profiles/default/skills/category-a"


def test_snapshot_from_commit_verifies(skills_repo: Path, tmp_path: Path) -> None:
    snap = tagged.snapshot_from_commit(skills_repo, "HEAD", tmp_path / "out")
    manifest, issues = verify_snapshot(snap)
    assert issues == []
    assert manifest["snapshot_id"] == snap.name == gitsource.snapshot_id_for_commit(skills_repo, "HEAD")
    assert manifest["created_utc"] == "2026-12-29T14:10:54Z"
    assert set(manifest["profiles"]) == {"default", "acme"}
    corpus = json.loads((snap / "skills-corpus.json").read_text())
    assert corpus["generatedAt"] == "2026-12-29T14:10:54Z"
    assert {s["modifiedAt"] for s in corpus["skills"]} == {"2026-12-29T14:10:54.000Z"}


def test_same_commit_gives_identical_files(skills_repo: Path, tmp_path: Path) -> None:
    a = tagged.snapshot_from_commit(skills_repo, "HEAD", tmp_path / "a")
    b = tagged.snapshot_from_commit(skills_repo, "HEAD", tmp_path / "b")
    for name in ("MANIFEST.json", "skills-corpus.json", "RESTORE.md"):
        assert (a / name).read_bytes() == (b / name).read_bytes()


def test_only_the_changed_skill_gets_a_new_date(skills_repo: Path) -> None:
    (skills_repo / CATEGORY / "skill-alpha/run.sh").write_text("echo changed\n")
    commit_all(skills_repo, "edit", "2026-12-30T09:00:00+00:00")
    assert gitsource.skill_modified_dates(skills_repo, "HEAD") == {
        "category-a/skill-alpha": "2026-12-30T09:00:00.000Z",
        "category-a/skill-beta": "2026-12-29T14:10:54.000Z",
    }


def test_wildcards_in_a_skill_name_are_literal(skills_repo: Path) -> None:
    for name in ("al*", "alpha"):
        (skills_repo / CATEGORY / name).mkdir()
        (skills_repo / CATEGORY / name / "SKILL.md").write_text("x\n")
    commit_all(skills_repo, "add", "2026-12-30T09:00:00+00:00")
    (skills_repo / CATEGORY / "alpha/SKILL.md").write_text("changed\n")
    commit_all(skills_repo, "edit", "2026-12-31T09:00:00+00:00")
    assert gitsource.skill_modified_dates(skills_repo, "HEAD")["category-a/al*"] == "2026-12-30T09:00:00.000Z"


def test_recorded_date_applies_until_the_skill_changes(skills_repo: Path) -> None:
    (skills_repo / "initial-skill-dates.json").write_text(json.dumps({"skills": {
        f"category-a/{name}": {
            "tree": git(skills_repo, "rev-parse", f"HEAD:{CATEGORY}/{name}"),
            "modifiedAt": "2026-07-25T19:54:59.000Z",
        }
        for name in ("skill-alpha", "skill-beta")
    }}))
    (skills_repo / CATEGORY / "skill-alpha/run.sh").write_text("echo changed\n")
    commit_all(skills_repo, "edit", "2026-12-30T09:00:00+00:00")
    assert gitsource.skill_modified_dates(skills_repo, "HEAD") == {
        "category-a/skill-alpha": "2026-12-30T09:00:00.000Z",
        "category-a/skill-beta": "2026-07-25T19:54:59.000Z",
    }


def test_dates_refuse_a_shallow_clone(skills_repo: Path, tmp_path: Path) -> None:
    (skills_repo / "note").write_text("x")  # a second commit, so depth 1 really is shallow
    commit_all(skills_repo, "note", "2026-12-30T09:00:00+00:00")
    shallow = tmp_path / "shallow"
    git(tmp_path, "clone", "-q", "--depth", "1", f"file://{skills_repo}", str(shallow))
    with pytest.raises(gitsource.GitSourceError, match="git fetch --unshallow"):
        gitsource.skill_modified_dates(shallow, "HEAD")
    snap = tagged.snapshot_from_commit(shallow, "HEAD", tmp_path / "out", include_corpus=False)
    assert verify_snapshot(snap)[1] == []
    assert not (snap / "skills-corpus.json").exists()
