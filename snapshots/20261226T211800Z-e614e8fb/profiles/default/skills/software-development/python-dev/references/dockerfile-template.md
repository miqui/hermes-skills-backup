# Python Dockerfile Template Notes

Use this as a starting point for containerized Python services when the repo does not already define a different container strategy.

## Preferred characteristics

- multi-stage build
- slim Python base image
- non-root runtime user
- minimal runtime filesystem contents
- `.dockerignore` present

## Example template

```dockerfile
# syntax=docker/dockerfile:1

FROM python:3.11-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=0

WORKDIR /app

COPY --from=ghcr.io/astral-sh/uv:0.11.7 /uv /usr/local/bin/uv
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project --compile-bytecode

FROM python:3.11-slim AS runtime

WORKDIR /app

RUN useradd --create-home --uid 1001 appuser

COPY --from=builder --chown=appuser:appuser /app/.venv ./.venv
COPY --chown=appuser:appuser app/ ./app/

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

USER appuser

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

## Notes

- the builder copies only `pyproject.toml` and `uv.lock`, so `--no-install-project` is required: the source and README are not there to build. The runtime stage copies `app/` and runs it from `/app` ([uv Docker guide](https://docs.astral.sh/uv/guides/integration/docker/#intermediate-layers), checked 2026-12-26)
- `--no-install-project` also means `[project.scripts]` commands are not installed and a `src/` layout is not importable; for those, copy the source and README into the builder and run a second `uv sync --locked --no-dev --no-editable` ([non-editable installs](https://docs.astral.sh/uv/guides/integration/docker/#non-editable-installs))
- `--locked` fails the build if `uv.lock` is out of date with `pyproject.toml`; `--frozen` skips that check
- `UV_PYTHON_DOWNLOADS=0` makes uv use the image's Python, which is the one the copied `.venv` needs in the runtime stage
- adjust the final `CMD` to match the real project entrypoint
- if the project is a CLI, use the CLI entrypoint instead of `uvicorn`
- if the project is Lambda-based, use a Lambda-compatible base image and packaging flow
- copy only what the runtime actually needs

## Verification baseline

```bash
hadolint Dockerfile
docker build -t <name>:latest .
```

## Common mistakes

- copying the full repo into runtime when only part is needed
- running as root by default
- forgetting `.dockerignore`
- documenting Docker commands that do not match the actual container entrypoint
