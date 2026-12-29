"""
hsb-publish — upload a snapshot's skills-corpus.json to S3 so that
d3-hermes-skill-corpus can read it.

The bucket, key layout, and object metadata are a contract with that repo's
`scripts/lib/s3-corpus-store.mjs`, which reads the corpus back (its server with
CORPUS_SOURCE=s3, and `npm run corpus:pull`):

    s3://<bucket>/archive/<UTC timestamp>/skills-corpus.json   history copy
    s3://<bucket>/latest/skills-corpus.json                    what readers load

The snapshot is fully re-verified and the corpus is checked against the
reader's rules before any S3 call. The uploaded bytes are exactly the ones
hashed in MANIFEST.json. The archive copy is written first, so latest/ never
points at content that has no history entry.

Credentials come only from the AWS default chain (AWS_PROFILE, SSO, env vars,
roles) and are never read or logged here. The bucket is never created or
reconfigured: `npm run corpus:publish` in d3-hermes-skill-corpus owns that.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from hermes_skills_backup.checks import has_errors, verify_snapshot
from hermes_skills_backup.common import (
    CORPUS_FILENAME,
    list_snapshot_ids,
)
from hermes_skills_backup.gitsource import GitSourceError, find_repo, has_untagged_changes, list_snapshot_tags
from hermes_skills_backup.tagged import open_snapshot

DEFAULT_BUCKET = "hermes-agent-skill-corpus"
DEFAULT_REGION = "us-east-1"
LATEST_KEY = f"latest/{CORPUS_FILENAME}"
MAX_TREE_DEPTH = 100
_MAX_REPORTED_PROBLEMS = 10


class PublishError(RuntimeError):
    """An expected failure, with a message that says what to do about it."""


def _env(name: str) -> Optional[str]:
    """Env var value, treating empty strings as unset (as the reader does)."""
    return os.environ.get(name, "").strip() or None


def archive_key(now: datetime) -> str:
    return f"archive/{now.astimezone(timezone.utc):%Y%m%dT%H%M%SZ}/{CORPUS_FILENAME}"


# ---------------------------------------------------------------------------
# Reader contract (mirrors collectCorpusProblems in s3-corpus-store.mjs)
# ---------------------------------------------------------------------------

def _is_str_list(value: object) -> bool:
    return isinstance(value, list) and all(isinstance(v, str) for v in value)


def _node_problems(node: object, where: str, depth: int) -> List[str]:
    if not isinstance(node, dict):
        return [f"{where} must be an object"]
    problems = [f"{where}.{f} must be a string" for f in ("id", "name") if not isinstance(node.get(f), str)]
    if node.get("type") not in ("root", "group", "skill"):
        problems.append(f"{where}.type must be one of root|group|skill")
    if "skillId" in node and not isinstance(node["skillId"], str):
        problems.append(f"{where}.skillId must be a string when present")
    children = node.get("children", [])
    if not isinstance(children, list):
        return problems + [f"{where}.children must be an array when present"]
    if children and depth >= MAX_TREE_DEPTH:
        return problems + [f"{where}.children exceeds the maximum tree depth of {MAX_TREE_DEPTH}"]
    for i, child in enumerate(children):
        problems += _node_problems(child, f"{where}.children[{i}]", depth + 1)
    return problems


def corpus_problems(corpus: object) -> List[str]:
    """Everything that would make the reader reject or fail to render *corpus*."""
    if not isinstance(corpus, dict):
        return ["top-level value must be a JSON object"]
    problems: List[str] = []

    skills = corpus.get("skills")
    if not isinstance(skills, list):
        problems.append('"skills" must be an array')
        skills = None
    seen: "set[str]" = set()
    for i, skill in enumerate(skills or []):
        where = f"skills[{i}]"
        if not isinstance(skill, dict):
            problems.append(f"{where} must be an object")
            continue
        for field in ("id", "name", "slug", "path"):
            value = skill.get(field)
            if not isinstance(value, str) or not value.strip():
                problems.append(f"{where}.{field} must be a non-empty string")
        for field in ("tags", "relatedSkills", "categoryPath"):
            if not _is_str_list(skill.get(field)):
                problems.append(f"{where}.{field} must be an array of strings")
        for field in ("description", "author", "version", "summary", "skillFile", "bodyMarkdown"):
            if field in skill and not isinstance(skill[field], str):
                problems.append(f"{where}.{field} must be a string when present")
        skill_id = skill.get("id")
        if isinstance(skill_id, str):
            if skill_id in seen:
                problems.append(f"{where}.id is a duplicate ({skill_id!r})")
            seen.add(skill_id)

    problems += _node_problems(corpus.get("tree"), "tree", 0)

    if "sourceRoot" in corpus and not isinstance(corpus["sourceRoot"], str):
        problems.append('"sourceRoot" must be a string when present')

    stats = corpus.get("stats")
    if not isinstance(stats, dict):
        problems.append('"stats" must be an object')
    else:
        if skills is not None and stats.get("skillCount") != len(skills):
            problems.append(f"stats.skillCount ({stats.get('skillCount')!r}) does not match skills.length ({len(skills)})")
        for field in ("nodeCount", "maxDepth"):
            if field in stats and (isinstance(stats[field], bool) or not isinstance(stats[field], (int, float))):
                problems.append(f"stats.{field} must be a number when present")
    return problems


# ---------------------------------------------------------------------------
# Loading and uploading
# ---------------------------------------------------------------------------

def load_verified_corpus(snapshot_dir: Path) -> "tuple[bytes, dict, str]":
    """Return (bytes, parsed corpus, sha256) from a snapshot that verifies cleanly."""
    manifest, issues = verify_snapshot(snapshot_dir)
    if manifest is None or has_errors(issues):
        shown = "\n".join(f"  {i}" for i in issues[:_MAX_REPORTED_PROBLEMS])
        raise PublishError(f"Snapshot {snapshot_dir.name} failed verification; nothing was uploaded.\n{shown}")

    artifact = (manifest.get("root_artifacts") or {}).get(CORPUS_FILENAME)
    if artifact is None:
        raise PublishError(f"Snapshot {snapshot_dir.name} has no {CORPUS_FILENAME}. Publish a newer snapshot.")

    body = (snapshot_dir / CORPUS_FILENAME).read_bytes()
    sha256 = hashlib.sha256(body).hexdigest()
    if sha256 != artifact["sha256"]:
        raise PublishError(f"{CORPUS_FILENAME} changed while it was being read; nothing was uploaded.")

    try:
        corpus = json.loads(body)
    except ValueError as exc:
        raise PublishError(f"{CORPUS_FILENAME} is not valid JSON: {exc}") from exc
    problems = corpus_problems(corpus)
    if problems:
        shown = "; ".join(problems[:_MAX_REPORTED_PROBLEMS])
        more = len(problems) - _MAX_REPORTED_PROBLEMS
        raise PublishError(
            f"{CORPUS_FILENAME} would be rejected by d3-hermes-skill-corpus: {shown}"
            + (f"; ...and {more} more" if more > 0 else "")
        )
    return body, corpus, sha256


def create_s3_client(region: str):
    try:
        import boto3
    except ImportError as exc:
        raise PublishError('Publishing needs boto3. Install it with: pip install -e ".[s3]"') from exc
    from botocore.exceptions import BotoCoreError

    try:
        # A custom endpoint (LocalStack/MinIO) uses the same variable as the reader.
        return boto3.client("s3", region_name=region, endpoint_url=_env("CORPUS_S3_ENDPOINT"))
    except (BotoCoreError, ValueError) as exc:  # e.g. unknown AWS_PROFILE, malformed endpoint
        raise PublishError(f"Could not set up the S3 client; nothing was uploaded: {exc}") from exc


def _describe_upload_error(exc: Exception, bucket: str, key: str, region: str) -> str:
    code = getattr(exc, "response", {}).get("Error", {}).get("Code", "")
    hints = {
        "NoSuchBucket": 'The bucket does not exist. Create it with "npm run corpus:publish" in '
                        "d3-hermes-skill-corpus, or check --bucket / CORPUS_S3_BUCKET.",
        "AccessDenied": "The AWS identity needs s3:PutObject on latest/* and archive/* in this bucket.",
        "PermanentRedirect": f"The bucket is not in {region}. Set --region or AWS_REGION to its region.",
    }
    hint = hints.get(code)
    if type(exc).__name__ in ("NoCredentialsError", "PartialCredentialsError"):
        hint = "Set AWS_PROFILE, or configure another source in the AWS default credential chain."
    elif code in ("ExpiredToken", "InvalidAccessKeyId", "InvalidToken", "SignatureDoesNotMatch"):
        hint = "AWS rejected the credentials. Refresh them and retry."
    return f"Upload to s3://{bucket}/{key} failed: {exc}" + (f"\n  {hint}" if hint else "")


def upload(client, bucket: str, region: str, keys: List[str], body: bytes, metadata: "dict[str, str]") -> None:
    for key in keys:
        try:
            client.put_object(
                Bucket=bucket,
                Key=key,
                Body=body,
                ContentType="application/json",
                ServerSideEncryption="AES256",
                Metadata=metadata,
            )
        except Exception as exc:  # noqa: BLE001 - botocore is optional, so its types can't be named here
            raise PublishError(_describe_upload_error(exc, bucket, key, region)) from exc
        print(f"✓ Uploaded s3://{bucket}/{key}")


def publish(args: argparse.Namespace, client=None, now: Optional[datetime] = None) -> None:
    snapshots_dir = args.snapshots_dir.expanduser().resolve()
    snapshot_id = args.snapshot_id
    if snapshot_id is None:
        repo = find_repo(snapshots_dir)
        # Folders are from before tags, so they only count while there are no tags.
        ids = (list_snapshot_tags(repo) if repo else []) or list_snapshot_ids(snapshots_dir)
        if not ids:
            raise PublishError(f"No snapshots found in {snapshots_dir}")
        snapshot_id = ids[-1]  # ids start with a UTC timestamp, so the last is the newest
        if repo and has_untagged_changes(repo):
            raise PublishError(
                f"main has skill changes that are not in the newest snapshot here ({snapshot_id}). "
                "Run git fetch --tags, or check the Tag Snapshot workflow. "
                "To publish an older snapshot on purpose, pass --snapshot-id."
            )
    with open_snapshot(snapshots_dir, snapshot_id) as snapshot_dir:
        body, corpus, sha256 = load_verified_corpus(snapshot_dir)
    bucket = args.bucket or _env("CORPUS_S3_BUCKET") or DEFAULT_BUCKET
    region = args.region or _env("AWS_REGION") or DEFAULT_REGION
    keys = [LATEST_KEY]
    if not args.no_archive:
        keys.insert(0, archive_key(now or datetime.now(timezone.utc)))

    print(f"Snapshot : {snapshot_id} (verified)")
    print(f"Skills   : {len(corpus['skills'])} (generated {corpus.get('generatedAt', 'unknown')})")
    print(f"Corpus   : {len(body)} bytes, sha256 {sha256}")
    print(f"Bucket   : {bucket} ({region})")
    if any("bodyMarkdown" not in s for s in corpus["skills"]):
        print(
            "! This snapshot predates bodyMarkdown, so the explorer will show no markdown previews.",
            file=sys.stderr,
        )

    if args.dry_run:
        print("[dry-run] No S3 calls were made. Would upload:")
        for key in keys:
            print(f"  s3://{bucket}/{key}")
        return

    upload(client or create_s3_client(region), bucket, region, keys, body, {
        "sha256": sha256,  # the reader checks the downloaded bytes against this
        "skill-count": str(len(corpus["skills"])),
        "generated-at": str(corpus.get("generatedAt", "unknown")),
        "snapshot-id": snapshot_id,
    })


def main(argv: "list[str]" = None, client=None) -> int:
    parser = argparse.ArgumentParser(
        prog="hsb-publish",
        description="Publish a snapshot's skills-corpus.json to S3 for d3-hermes-skill-corpus.",
    )
    parser.add_argument("--snapshots-dir", type=Path, default=Path("snapshots"), metavar="DIR")
    parser.add_argument("--snapshot-id", default=None, metavar="ID", help="Snapshot tag or folder to publish (default: the newest)")
    parser.add_argument(
        "--bucket", default=None, metavar="NAME",
        help=f"Target bucket (default: $CORPUS_S3_BUCKET or {DEFAULT_BUCKET})",
    )
    parser.add_argument(
        "--region", default=None, metavar="REGION",
        help=f"Bucket region (default: $AWS_REGION or {DEFAULT_REGION})",
    )
    parser.add_argument("--no-archive", action="store_true", help="Only update latest/, skip the archive/ copy")
    parser.add_argument("--dry-run", action="store_true", help="Verify and print the plan without calling S3")
    args = parser.parse_args(argv)

    try:
        publish(args, client=client)
    except (PublishError, GitSourceError) as exc:
        print(f"✗ {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
