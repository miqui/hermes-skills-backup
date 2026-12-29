"""hsb-validate --working-tree: checking skills before they are committed."""
from __future__ import annotations

import shutil
from pathlib import Path
from typing import List

import pytest
from conftest import git

from hermes_skills_backup import validate

SKILL = "profiles/default/skills/category-a/skill-alpha"


def args(repo: Path) -> List[str]:
    return ["--working-tree", "--repo", str(repo)]


def test_uncommitted_skill_is_checked(skills_repo: Path, capsys: pytest.CaptureFixture) -> None:
    assert validate.main(args(skills_repo)) == 0
    new = skills_repo / "profiles/default/skills/category-a/broken"
    new.mkdir()
    (new / "SKILL.md").write_text("# no frontmatter\n")
    assert validate.main(args(skills_repo)) == 1
    assert "category-a/broken/SKILL.md" in capsys.readouterr().err


def test_deleted_file_is_not_an_error(skills_repo: Path) -> None:
    (skills_repo / SKILL / "run.sh").unlink()
    assert validate.main(args(skills_repo)) == 0


def test_ignored_file_is_named(skills_repo: Path, capsys: pytest.CaptureFixture) -> None:
    (skills_repo / ".gitignore").write_text(".coverage\n.DS_Store\n")
    (skills_repo / SKILL / ".coverage").write_text("x")
    (skills_repo / SKILL / ".DS_Store").write_text("x")
    assert validate.main(args(skills_repo)) == 0
    err = capsys.readouterr().err
    assert f"{SKILL}/.coverage" in err and "git ignores" in err
    assert ".DS_Store" not in err


def test_symlink_is_rejected(skills_repo: Path, capsys: pytest.CaptureFixture) -> None:
    (skills_repo / SKILL / "link").symlink_to("/etc/hosts")
    assert validate.main(args(skills_repo)) == 1
    assert f"{SKILL}/link" in capsys.readouterr().err


def test_missing_profiles_folder(skills_repo: Path, capsys: pytest.CaptureFixture) -> None:
    shutil.rmtree(skills_repo / "profiles")
    assert validate.main(args(skills_repo)) == 1
    assert "no profiles/ folder" in capsys.readouterr().err


def test_nested_git_repo_is_rejected(skills_repo: Path, capsys: pytest.CaptureFixture) -> None:
    """Git would store a cloned skill as a link to another repo, not as files."""
    clone = skills_repo / "profiles/default/skills/category-a/cloned"
    clone.mkdir()
    (clone / "SKILL.md").write_text("---\nname: cloned\ndescription: x\n---\n")
    git(clone, "init", "-q")
    git(clone, "add", "-A")
    git(clone, "commit", "-q", "-m", "x")
    assert validate.main(args(skills_repo)) == 1
    assert "category-a/cloned" in capsys.readouterr().err
