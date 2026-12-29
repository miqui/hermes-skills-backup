"""Tests for hsb-tag, which validates a commit and tags it as a snapshot."""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from conftest import commit_all, git

from hermes_skills_backup import gitsource, tag


def test_tags_the_commit_and_prints_only_the_id(skills_repo: Path, capsys: pytest.CaptureFixture) -> None:
    sha = gitsource.resolve_commit(skills_repo, "HEAD")
    assert tag.main(["--repo", str(skills_repo)]) == 0
    sid = f"20261229T141054Z-{sha[:8]}"
    assert capsys.readouterr().out == f"{sid}\n"
    assert gitsource.resolve_commit(skills_repo, f"refs/tags/{sid}") == sha
    assert git(skills_repo, "tag", "--list", "--format=%(contents:subject)") == f"Snapshot {sid}: 3 skills"


def test_running_twice_is_harmless(skills_repo: Path, capsys: pytest.CaptureFixture) -> None:
    assert tag.main(["--repo", str(skills_repo)]) == 0
    first = capsys.readouterr().out
    assert tag.main(["--repo", str(skills_repo)]) == 0
    assert capsys.readouterr().out == first
    assert len(gitsource.list_snapshot_tags(skills_repo)) == 1


def test_older_commit_can_be_tagged_later(skills_repo: Path, capsys: pytest.CaptureFixture) -> None:
    first = gitsource.resolve_commit(skills_repo, "HEAD")
    (skills_repo / "note").write_text("x")
    commit_all(skills_repo, "note", "2026-12-30T09:00:00+00:00")
    assert tag.main(["--repo", str(skills_repo), "--commit", first]) == 0
    assert capsys.readouterr().out == f"20261229T141054Z-{first[:8]}\n"


def test_invalid_skills_are_not_tagged(skills_repo: Path, capsys: pytest.CaptureFixture) -> None:
    (skills_repo / "profiles/default/skills/category-a/skill-alpha/SKILL.md").write_text("# broken\n")
    commit_all(skills_repo, "break", "2026-12-30T09:00:00+00:00")
    assert tag.main(["--repo", str(skills_repo)]) == 1
    captured = capsys.readouterr()
    assert captured.out == "" and "skill-alpha/SKILL.md" in captured.err
    assert gitsource.list_snapshot_tags(skills_repo) == []


def test_unknown_commit(skills_repo: Path, capsys: pytest.CaptureFixture) -> None:
    assert tag.main(["--repo", str(skills_repo), "--commit", "nope"]) == 1
    assert capsys.readouterr().err.startswith("✗ ")


def test_bad_dates_file_is_reported_cleanly(skills_repo: Path, capsys: pytest.CaptureFixture) -> None:
    (skills_repo / "initial-skill-dates.json").write_text('{"skills": {"category-a/skill-alpha": {}}}')
    commit_all(skills_repo, "dates", "2026-12-30T09:00:00+00:00")
    assert tag.main(["--repo", str(skills_repo)]) == 1
    err = capsys.readouterr().err
    assert "initial-skill-dates.json" in err and "category-a/skill-alpha" in err


def test_non_utf8_file_name_is_reported_cleanly(skills_repo: Path, capsys: pytest.CaptureFixture) -> None:
    blob = git(skills_repo, "rev-parse", "HEAD:profiles/default/skills/category-a/skill-alpha/run.sh")
    entry = f"100644 {blob}\tprofiles/default/skills/category-a/skill-alpha/".encode() + b"caf\xe9.md\0"
    subprocess.run(["git", "-C", str(skills_repo), "update-index", "-z", "--index-info"], input=entry, check=True)
    git(skills_repo, "commit", "-q", "-m", "latin-1 name")
    assert tag.main(["--repo", str(skills_repo)]) == 1
    assert "not valid UTF-8" in capsys.readouterr().err


def test_log_settings_do_not_break_dates(
    skills_repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture,
) -> None:
    fake_gpg = tmp_path / "gpg"
    fake_gpg.write_text("#!/bin/sh\necho 'gpg: cannot check signature' >&2\nexit 1\n")
    fake_gpg.chmod(0o755)
    git(skills_repo, "config", "log.showSignature", "true")
    git(skills_repo, "config", "gpg.program", str(fake_gpg))
    raw = git(skills_repo, "cat-file", "commit", "HEAD").replace(
        "\n\n", "\ngpgsig -----BEGIN PGP SIGNATURE-----\n \n x\n -----END PGP SIGNATURE-----\n\n", 1) + "\n"
    signed = subprocess.run(
        ["git", "-C", str(skills_repo), "hash-object", "-t", "commit", "-w", "--stdin"],
        input=raw, text=True, check=True, capture_output=True).stdout.strip()
    git(skills_repo, "reset", "-q", "--hard", signed)
    assert tag.main(["--repo", str(skills_repo)]) == 0
    assert capsys.readouterr().out == f"20261229T141054Z-{signed[:8]}\n"
