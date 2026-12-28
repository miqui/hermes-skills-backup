---
name: huggingface-hub
description: Search, download and upload models and datasets with hf.
version: 1.1.0
author: Hugging Face
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [huggingface, hf, models, datasets, hub, mlops]
    related_skills: [llama-cpp, trl-fine-tuning]
---

# Hugging Face CLI (`hf`) Reference Guide

The `hf` command is the modern command-line interface for interacting with the Hugging Face Hub, providing tools to manage repositories, models, datasets, and Spaces.

> **IMPORTANT:** The `hf` command replaces the now deprecated `huggingface-cli` command.

## Quick Start
*   **Installation:** `uv tool install huggingface_hub` or `pip install -U huggingface_hub`. The official script (`curl -LsSf https://hf.co/cli/install.sh | bash`) also works; download and read it first.
*   **Help:** Use `hf --help` to view all available functions and real-world examples.
*   **Authentication:** Run `hf auth login`, or set the `HF_TOKEN` environment variable from a secret store. Avoid `--token`: the value ends up in shell history and the process list. Use a read-only token unless you need to write.

## Ask Before Running

These commands delete data, publish it or cost money. Show the exact target and get the user's confirmation first. Do not add `-y` / `--yes` to skip a prompt unless the user asked for that.

*   **Delete:** `hf repos delete` (irreversible), `hf repos delete-files`, `hf repos branch delete`, `hf repos tag delete`, `hf upload --delete`, `hf buckets delete`, `hf buckets rm --recursive`, `hf sync --delete`, `hf endpoints delete`, `hf cache rm` and `hf cache prune`. The bucket and cache removal commands and `hf sync` accept `--dry-run`.
*   **Publish:** `hf upload` and `hf repos create` make a public repository unless you pass `--private` or the organization defaults to private. Check for secrets and personal data.
*   **Cost:** `hf jobs run`, `hf jobs uv run`, `hf endpoints deploy`, and paid Space hardware.

---

## Core Commands

### General Operations
*   `hf download REPO_ID`: Download files from the Hub.
*   `hf upload REPO_ID`: Upload files/folders (recommended for single-commit; also handles resumable uploads of large directories).
*   `hf upload-large-folder` was removed in huggingface_hub 2.x; re-run `hf upload` to resume an interrupted folder upload.
*   `hf cp SRC DST`: Copy files between local paths, repositories, and buckets.
*   `hf sync`: Sync files between a local directory and a bucket.
*   `hf env` / `hf version`: View environment and version details.

### Authentication (`hf auth`)
*   `login` / `logout`: Manage sessions using tokens from [huggingface.co/settings/tokens](https://huggingface.co/settings/tokens).
*   `list` / `switch`: Manage and toggle between multiple stored access tokens.
*   `whoami`: Identify the currently logged-in account.

### Repository Management (`hf repos`)
*   `create` / `delete`: Create or permanently remove repositories.
*   `duplicate`: Clone a model, dataset, or Space to a new ID.
*   `move`: Transfer a repository between namespaces.
*   `branch` / `tag`: Manage Git-like references.
*   `delete-files`: Remove specific files using patterns.

---

## Specialized Hub Interactions

### Datasets & Models
*   **Datasets:** `hf datasets list`, `info`, and `parquet` (list parquet URLs).
*   **SQL Queries:** `hf datasets sql SQL` — Execute raw SQL via DuckDB against dataset parquet URLs.
*   **Models:** `hf models list` and `info`.
*   **Papers:** `hf papers ls` — View daily papers.

### Discussions & Pull Requests (`hf discussions`)
*   Manage the lifecycle of Hub contributions: `list`, `create`, `info`, `comment`, `close`, `reopen`, and `rename`.
*   `diff`: View changes in a PR.
*   `merge`: Finalize pull requests.

### Infrastructure & Compute
*   **Endpoints:** Deploy and manage Inference Endpoints (`deploy`, `pause`, `resume`, `scale-to-zero`, `catalog`).
*   **Jobs:** Run compute tasks on HF infrastructure. Includes `hf jobs uv` for running Python scripts with inline dependencies and `stats` for resource monitoring.
*   **Spaces:** Manage interactive apps. Includes `dev-mode` and `hot-reload` for Python files without full restarts.

### Storage & Automation
*   **Buckets:** Full S3-like bucket management (`create`, `cp`, `mv`, `rm`, `sync`).
*   **Cache:** Manage local storage with `list`, `prune` (remove detached revisions), and `verify` (checksum checks).
*   **Webhooks:** Automate workflows by managing Hub webhooks (`create`, `list`, `update`, `enable`/`disable`, `delete`).
*   **Collections:** Organize Hub items into collections (`add-item`, `update`, `list`).

---

## Advanced Usage & Tips

### Global Flags
*   `--format json`: Produces machine-readable output for automation.
*   `-q` / `--quiet`: Limits output to IDs only.

### Extensions & Skills
*   **Extensions:** Extend CLI functionality via GitHub repositories using `hf extensions install [OWNER/]hf-<name>`. This runs third-party code; install only from sources you trust.
*   **Skills:** Manage AI assistant skills with `hf skills add`.
