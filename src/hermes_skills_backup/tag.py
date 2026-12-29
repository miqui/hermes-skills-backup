"""
hsb-tag — validate a commit's skills and tag it as a snapshot.

The tag is created locally and never pushed. Only the snapshot ID goes to
stdout, so CI can capture it; everything else goes to stderr. Tagging the same
commit again changes nothing.

Usage
-----
    hsb-tag
    hsb-tag --commit <sha>
"""
from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

from hermes_skills_backup import gitsource
from hermes_skills_backup.checks import has_errors, validate_snapshot
from hermes_skills_backup.tagged import snapshot_from_commit


def tag_commit(repo: Path, ref: str) -> str:
    """Validate and tag *ref*. Returns the snapshot ID. Raises GitSourceError if it is not valid."""
    sha = gitsource.resolve_commit(repo, ref)
    snapshot_id = gitsource.snapshot_id_for_commit(repo, sha)
    if gitsource.has_snapshot_tag(repo, snapshot_id):
        if gitsource.resolve_commit(repo, f"refs/tags/{snapshot_id}") != sha:
            raise gitsource.GitSourceError(f"Tag {snapshot_id} exists but points at another commit")
        print(f"{snapshot_id} is already tagged", file=sys.stderr)
        return snapshot_id

    with tempfile.TemporaryDirectory(prefix="hsb-tag-") as tmp:
        manifest, issues = validate_snapshot(snapshot_from_commit(repo, sha, Path(tmp)))
    for issue in issues:
        print(f"  {issue}", file=sys.stderr)
    if manifest is None or has_errors(issues):
        raise gitsource.GitSourceError(f"Commit {sha[:12]} is not valid, so it was not tagged")

    skills = sum(
        1 for profile in manifest["profiles"].values() for rel in profile["files"] if Path(rel).name == "SKILL.md"
    )
    gitsource.create_tag(repo, snapshot_id, sha, f"Snapshot {snapshot_id}: {skills} skills")
    print(f"✓ Tagged {sha[:12]} as {snapshot_id} ({skills} skills)", file=sys.stderr)
    return snapshot_id


def main(argv: "list[str]" = None) -> int:
    parser = argparse.ArgumentParser(
        prog="hsb-tag",
        description="Validate a commit's skills and tag it as a snapshot. Does not push.",
    )
    parser.add_argument("--commit", default="HEAD", metavar="REF", help="Commit to tag (default: HEAD)")
    parser.add_argument("--repo", type=Path, default=Path("."), metavar="DIR", help="Repo (default: current directory)")
    args = parser.parse_args(argv)
    try:
        repo = gitsource.find_repo(args.repo)
        if repo is None:
            raise gitsource.GitSourceError(f"Not inside a git repo: {args.repo}")
        print(tag_commit(repo, args.commit))
    except gitsource.GitSourceError as exc:
        print(f"✗ {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
