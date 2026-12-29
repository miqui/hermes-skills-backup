"""hsb-validate --working-tree: checking skills before they are committed."""
from __future__ import annotations

import shutil
from pathlib import Path
from typing import List

import pytest
from conftest import commit_all, git

from hermes_skills_backup import gitsource, tag, validate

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


@pytest.mark.parametrize("path", [
    "profiles/default/auth.json",
    "profiles/default/skill/typo/SKILL.md",
    "profiles/work/software-development/x/SKILL.md",
    "profiles/default/skills/.env",
    "profiles/default/skills/.archive/old/SKILL.md",
    "profiles/default/skills/category-a/skill-alpha/__pycache__/keep.txt",
])
def test_file_that_would_be_left_out_is_an_error(
    skills_repo: Path, path: str, capsys: pytest.CaptureFixture,
) -> None:
    target = skills_repo / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("---\nname: x\ndescription: x\n---\n")
    assert validate.main(args(skills_repo)) == 1
    assert path in capsys.readouterr().err
    commit_all(skills_repo, "misplaced", "2026-12-30T09:00:00+00:00")
    assert tag.main(["--repo", str(skills_repo)]) == 1
    assert path in capsys.readouterr().err
    assert gitsource.list_snapshot_tags(skills_repo) == []


def test_names_differing_only_by_case_are_rejected(
    skills_repo: Path, capsys: pytest.CaptureFixture,
) -> None:
    """macOS would keep only one of the two files on restore."""
    blob = git(skills_repo, "rev-parse", f"HEAD:{SKILL}/run.sh")
    git(skills_repo, "update-index", "--add", "--cacheinfo", f"100644,{blob},{SKILL}/RUN.sh")
    git(skills_repo, "commit", "-q", "-m", "case")
    assert tag.main(["--repo", str(skills_repo)]) == 1
    err = capsys.readouterr().err
    assert f"{SKILL}/RUN.sh" in err and f"{SKILL}/run.sh" in err


@pytest.mark.parametrize("name, expected", [
    ("RUN.SH/info.txt", "differ only by case"),  # clashes with the file run.sh
    ("a\\b.md", "backslash"),
])
def test_names_that_cannot_be_restored_everywhere_are_rejected(
    skills_repo: Path, name: str, expected: str, capsys: pytest.CaptureFixture,
) -> None:
    blob = git(skills_repo, "rev-parse", f"HEAD:{SKILL}/run.sh")
    git(skills_repo, "update-index", "--add", "--cacheinfo", f"100644,{blob},{SKILL}/{name}")
    git(skills_repo, "commit", "-q", "-m", "name")
    assert tag.main(["--repo", str(skills_repo)]) == 1
    assert expected in capsys.readouterr().err


def test_bad_dates_file_fails_before_merge(skills_repo: Path, capsys: pytest.CaptureFixture) -> None:
    (skills_repo / "initial-skill-dates.json").write_text('{"skills": {"category-a/skill-alpha": {}}}')
    assert validate.main(args(skills_repo)) == 1
    assert "initial-skill-dates.json" in capsys.readouterr().err
    (skills_repo / "initial-skill-dates.json").write_text('{"skills": {}}')
    assert validate.main(args(skills_repo)) == 0
