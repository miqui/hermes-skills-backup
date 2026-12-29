"""The hsb-* commands given a snapshot tag instead of a snapshots/<id> folder."""
from __future__ import annotations

from pathlib import Path
from typing import List, Tuple

import pytest
from conftest import FakeS3, commit_all, git

from hermes_skills_backup import gitsource, publish, restore, validate, verify
from hermes_skills_backup.snapshot import create_snapshot


@pytest.fixture(autouse=True)
def clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("CORPUS_S3_BUCKET", "AWS_REGION"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture()
def tagged_repo(skills_repo: Path) -> Tuple[Path, str]:
    snapshot_id = gitsource.snapshot_id_for_commit(skills_repo, "HEAD")
    git(skills_repo, "tag", snapshot_id)
    return skills_repo, snapshot_id


def snaps(repo: Path) -> List[str]:
    return ["--snapshots-dir", str(repo / "snapshots")]


def test_restore_from_tag(tagged_repo: Tuple[Path, str], tmp_path: Path) -> None:
    repo, sid = tagged_repo
    target = tmp_path / "home"
    args = [*snaps(repo), "--snapshot-id", sid, "--target-hermes-home", str(target)]
    assert restore.main(args) == 0
    assert not target.exists()
    assert restore.main([*args, "--apply"]) == 0
    assert (target / "skills/category-a/skill-alpha/SKILL.md").is_file()
    assert (target / "profiles/acme/skills/category-b/skill-gamma/SKILL.md").is_file()


def test_verify_and_validate_a_tag(tagged_repo: Tuple[Path, str]) -> None:
    repo, sid = tagged_repo
    assert verify.main([*snaps(repo), "--snapshot-id", sid]) == 0
    assert validate.main([*snaps(repo), "--snapshot-id", sid]) == 0


def test_missing_tag_says_to_fetch(
    tagged_repo: Tuple[Path, str], tmp_path: Path, capsys: pytest.CaptureFixture,
) -> None:
    repo, _ = tagged_repo
    args = [*snaps(repo), "--snapshot-id", "20260101T000000Z-ffffffff"]
    assert restore.main([*args, "--target-hermes-home", str(tmp_path / "home")]) == 1
    assert "git fetch --tags" in capsys.readouterr().err
    for command in (verify, validate, publish):
        assert command.main(args) == 1
        assert "git fetch --tags" in capsys.readouterr().err


def test_shallow_clone_restores_but_does_not_publish(
    tagged_repo: Tuple[Path, str], tmp_path: Path, capsys: pytest.CaptureFixture,
) -> None:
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


@pytest.mark.parametrize("folder_id", ["20260725T000000Z-aaaaaaaa", "20991231T000000Z-aaaaaaaa"])
def test_publish_prefers_the_newest_tag_over_any_folder(
    tagged_repo: Tuple[Path, str], hermes_home: Path, folder_id: str,
) -> None:
    """Folders are from before tags. A later one is a local leftover, not the current skills."""
    repo, sid = tagged_repo
    create_snapshot(hermes_home, repo / "snapshots", snapshot_id=folder_id)
    client = FakeS3()
    assert publish.main(snaps(repo), client=client) == 0
    assert {p["Metadata"]["snapshot-id"] for p in client.puts} == {sid}


def test_publish_stops_when_the_newest_skills_are_not_tagged(
    tagged_repo: Tuple[Path, str], hermes_home: Path, capsys: pytest.CaptureFixture,
) -> None:
    repo, sid = tagged_repo
    assert publish.main([*snaps(repo), "--dry-run"]) == 0
    (repo / "profiles/default/skills/category-a/skill-alpha/run.sh").write_text("new\n")
    commit_all(repo, "edit", "2026-12-30T09:00:00+00:00")
    client = FakeS3()
    assert publish.main(snaps(repo), client=client) == 1
    assert client.puts == []
    assert "git fetch --tags" in capsys.readouterr().err
    # Naming a snapshot is how to publish an older one on purpose.
    assert publish.main([*snaps(repo), "--snapshot-id", sid], client=client) == 0


def test_publish_stops_in_a_clone_without_tags(
    tagged_repo: Tuple[Path, str], hermes_home: Path, tmp_path: Path, capsys: pytest.CaptureFixture,
) -> None:
    repo, _ = tagged_repo
    clone = tmp_path / "clone"
    git(tmp_path, "clone", "-q", "--no-tags", str(repo), str(clone))
    create_snapshot(hermes_home, clone / "snapshots", snapshot_id="20260725T000000Z-aaaaaaaa")
    client = FakeS3()
    assert publish.main(snaps(clone), client=client) == 1
    assert client.puts == []
    assert "git fetch --tags" in capsys.readouterr().err
