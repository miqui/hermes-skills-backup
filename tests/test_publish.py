"""Tests for hsb-publish: reader contract, upload parameters, and failure handling. No network."""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

import boto3
import pytest
from botocore.exceptions import NoCredentialsError
from botocore.stub import ANY, Stubber

from hermes_skills_backup import publish as publish_mod
from hermes_skills_backup.common import write_manifest
from hermes_skills_backup.snapshot import create_snapshot

OLD_ID = "20260725T000000Z-aaaaaaaa"
NEW_ID = "20260726T000000Z-00000000"


class FakeS3:
    """Records put_object calls; raises *error* on the call numbered *fail_at*."""

    def __init__(self, error: Exception = None, fail_at: int = 0) -> None:
        self.puts: "list[dict]" = []
        self.error = error
        self.fail_at = fail_at

    def put_object(self, **kwargs) -> dict:
        if self.error is not None and len(self.puts) == self.fail_at:
            raise self.error
        self.puts.append(kwargs)
        return {}


@pytest.fixture(autouse=True)
def clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("CORPUS_S3_BUCKET", "CORPUS_S3_ENDPOINT", "AWS_REGION"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture()
def snapshots(hermes_home: Path, tmp_path: Path) -> Path:
    out = tmp_path / "snapshots"
    create_snapshot(hermes_home, out, snapshot_id=OLD_ID)
    create_snapshot(hermes_home, out, snapshot_id=NEW_ID)
    return out


def run(snapshots: Path, *args: str, client=None) -> int:
    return publish_mod.main(["--snapshots-dir", str(snapshots), *args], client=client)


def rewrite_corpus(snapshot_dir: Path, corpus: dict) -> None:
    """Replace the corpus and re-hash it, so only the contract check can object."""
    path = snapshot_dir / "skills-corpus.json"
    path.write_text(json.dumps(corpus))
    manifest = json.loads((snapshot_dir / "MANIFEST.json").read_text())
    manifest["root_artifacts"]["skills-corpus.json"] = {
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "size_bytes": path.stat().st_size,
    }
    write_manifest(manifest, snapshot_dir / "MANIFEST.json")


def test_publishes_newest_snapshot_archive_first(snapshots: Path) -> None:
    client = FakeS3()
    assert run(snapshots, client=client) == 0

    archive, latest = client.puts
    assert re.fullmatch(r"archive/\d{8}T\d{6}Z/skills-corpus\.json", archive["Key"])
    assert latest["Key"] == "latest/skills-corpus.json"

    body = (snapshots / NEW_ID / "skills-corpus.json").read_bytes()
    for put in client.puts:
        assert put["Bucket"] == "hermes-agent-skill-corpus"
        assert put["Body"] == body
        assert put["ContentType"] == "application/json"
        assert put["ServerSideEncryption"] == "AES256"
        assert put["Metadata"]["sha256"] == hashlib.sha256(body).hexdigest()
        assert put["Metadata"]["skill-count"] == "2"
        assert put["Metadata"]["generated-at"] == json.loads(body)["generatedAt"]
        assert put["Metadata"]["snapshot-id"] == NEW_ID


def test_request_is_valid_for_the_real_s3_client(snapshots: Path) -> None:
    client = boto3.client("s3", region_name="us-east-1", aws_access_key_id="x", aws_secret_access_key="x")
    with Stubber(client) as stub:
        stub.add_response("put_object", {}, {
            "Bucket": "other", "Key": "latest/skills-corpus.json", "Body": ANY,
            "ContentType": "application/json", "ServerSideEncryption": "AES256", "Metadata": ANY,
        })
        assert run(snapshots, "--no-archive", "--bucket", "other", client=client) == 0
        stub.assert_no_pending_responses()


def test_explicit_snapshot_id_and_env_bucket(snapshots: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CORPUS_S3_BUCKET", "from-env")
    client = FakeS3()
    assert run(snapshots, "--snapshot-id", OLD_ID, client=client) == 0
    assert {p["Bucket"] for p in client.puts} == {"from-env"}
    assert {p["Metadata"]["snapshot-id"] for p in client.puts} == {OLD_ID}


def test_dry_run_makes_no_s3_calls(snapshots: Path, capsys: pytest.CaptureFixture) -> None:
    client = FakeS3()
    assert run(snapshots, "--dry-run", client=client) == 0
    assert client.puts == []
    assert "s3://hermes-agent-skill-corpus/latest/skills-corpus.json" in capsys.readouterr().out


def test_tampered_snapshot_is_not_uploaded(snapshots: Path) -> None:
    skill = next((snapshots / NEW_ID / "profiles").rglob("SKILL.md"))
    skill.write_text(skill.read_text() + "tampered\n")
    client = FakeS3()
    assert run(snapshots, client=client) == 1
    assert client.puts == []


def test_corpus_the_reader_would_reject_is_not_uploaded(snapshots: Path, capsys: pytest.CaptureFixture) -> None:
    snapshot_dir = snapshots / NEW_ID
    corpus = json.loads((snapshot_dir / "skills-corpus.json").read_text())
    corpus["skills"][0]["tags"] = None
    corpus["skills"][1]["id"] = corpus["skills"][0]["id"]
    corpus["stats"]["skillCount"] = 99
    corpus["tree"]["children"][0]["type"] = "folder"
    rewrite_corpus(snapshot_dir, corpus)

    client = FakeS3()
    assert run(snapshots, client=client) == 1
    assert client.puts == []
    err = capsys.readouterr().err
    for expected in ("skills[0].tags", "duplicate", "stats.skillCount", "tree.children[0].type"):
        assert expected in err


def test_old_snapshot_without_bodies_warns_but_publishes(snapshots: Path, capsys: pytest.CaptureFixture) -> None:
    snapshot_dir = snapshots / NEW_ID
    corpus = json.loads((snapshot_dir / "skills-corpus.json").read_text())
    for skill in corpus["skills"]:
        del skill["bodyMarkdown"]
    rewrite_corpus(snapshot_dir, corpus)

    client = FakeS3()
    assert run(snapshots, client=client) == 0
    assert len(client.puts) == 2
    assert "bodyMarkdown" in capsys.readouterr().err


def test_archive_failure_leaves_latest_untouched(snapshots: Path, capsys: pytest.CaptureFixture) -> None:
    client = FakeS3(error=NoCredentialsError())
    assert run(snapshots, client=client) == 1
    assert client.puts == []
    assert "AWS_PROFILE" in capsys.readouterr().err


def test_missing_bucket_message_is_actionable(snapshots: Path, capsys: pytest.CaptureFixture) -> None:
    client = boto3.client("s3", region_name="us-east-1", aws_access_key_id="x", aws_secret_access_key="x")
    with Stubber(client) as stub:
        stub.add_client_error("put_object", service_error_code="NoSuchBucket", http_status_code=404)
        assert run(snapshots, client=client) == 1
    assert "npm run corpus:publish" in capsys.readouterr().err


def test_missing_boto3_message_is_actionable(
    snapshots: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    monkeypatch.setitem(sys.modules, "boto3", None)
    assert run(snapshots) == 1
    assert ".[s3]" in capsys.readouterr().err


def test_unknown_aws_profile_is_reported_cleanly(
    snapshots: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    monkeypatch.setattr(boto3, "DEFAULT_SESSION", None)
    monkeypatch.setenv("AWS_PROFILE", "no-such-profile")
    assert run(snapshots) == 1
    assert "no-such-profile" in capsys.readouterr().err


@pytest.mark.parametrize("snapshot_id", ["../outside", "20260101T000000Z-ffffffff"])
def test_bad_snapshot_id(snapshots: Path, snapshot_id: str) -> None:
    client = FakeS3()
    assert run(snapshots, "--snapshot-id", snapshot_id, client=client) == 1
    assert client.puts == []


def test_no_snapshots(tmp_path: Path) -> None:
    assert run(tmp_path) == 1


def test_corpus_carries_body_and_resolved_related_ids(tmp_path: Path) -> None:
    skills = tmp_path / "home" / "skills"
    for folder, name, related in (("one", "one", "[ Two-Name , TWO, missing]"), ("two", "two-name", "[]")):
        (skills / "cat" / folder).mkdir(parents=True)
        (skills / "cat" / folder / "SKILL.md").write_text(
            f"---\nname: {name}\ndescription: d\nmetadata:\n  hermes:\n    related_skills: {related}\n---\n\n# {name}\n\nBody é.\n"
        )
    snapshot_dir = create_snapshot(tmp_path / "home", tmp_path / "snapshots")
    corpus = json.loads((snapshot_dir / "skills-corpus.json").read_text())
    one, two = corpus["skills"]
    assert one["bodyMarkdown"] == "# one\n\nBody é."
    assert one["relatedSkillIds"] == ["cat/two", "cat/two", None]
    assert two["relatedSkillIds"] == []
