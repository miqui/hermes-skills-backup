---
name: fastmcp-http-python-docker-server
description: Scaffold a FastMCP server exposed over streamable HTTP with env-based secrets, uv-based local runtime, tests, and hardened Docker assets.
version: 1.1.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [mcp, fastmcp, python, docker, uv, streamable-http]
---

# FastMCP HTTP Python + Docker Server

## When to Use

Use when creating a new FastMCP server that should:
- expose tools over `streamable-http`
- read API keys from environment variables
- support both local Python and Docker runtime paths
- include minimal tests and a README

## Workflow

1. Create the project under `/Users/miqui/development/<repo-name>` on this host.
2. Initialize git locally immediately.
3. Use Python 3.11+ with `uv`, even if `/usr/bin/python3` is older. FastMCP 4.2+ does not install on 3.10 (see FastMCP 4 Notes).
4. Create a package layout under `src/<package_name>/`.
5. Add:
   - `pyproject.toml`
   - `.env.example`
   - `.gitignore`
   - `.dockerignore`
   - `README.md`
   - `run_server.py`
   - `scripts/run-local.sh`
   - `scripts/run-docker.sh`
   - `tests/`
6. Install FastMCP into a local venv and introspect the installed API instead of guessing method names/signatures.
7. Configure authentication and start the server with `mcp.run(transport="http", ...)` exactly as shown in "Authentication and Network Exposure". Do this before the server is reachable from anything but loopback.
8. Verify with:
   - `uv pip install -e '.[dev]'`
   - `pytest`
   - a smoke import such as `mcp.http_app(path='/mcp', stateless_http=False)`
   - with auth configured, a request to `/mcp` without a token returns 401, and one with an unknown `Host` header returns 421
9. If the upstream API has a large or ambiguous parameter surface, validate documented parameter names/values before expanding the request model.
10. If Docker is unavailable on the host, still scaffold Docker assets and explicitly note they were not build-tested.

## FastMCP 4 Notes

Checked on 2026-12-26 against PyPI, the FastMCP docs and an installed `fastmcp==4.2.11`. Re-check before relying on any of it; step 6 still applies.

- The package name is `fastmcp` on PyPI. Current release: 4.2.11 (2026-12-22), built on the MCP Python SDK v2 (`mcp>=2.3,<3`).
- Python: 4.2.0 and later require `>=3.11`. Releases 4.0 to 4.1.8 and all of 3.x still accepted 3.10, so on a 3.10 interpreter an unpinned install silently resolves to 4.1.8, which is older than the 2026-12-22 security releases. Set `requires-python = ">=3.11"` and use `uv` to create the virtualenv instead of forcing the system interpreter.
- Other floors: `pydantic>=2.12`, `starlette>=1.0.1`.
- Pin `fastmcp>=4.2.11,<4.3` and commit `uv.lock`. Upstream states that minor releases may contain breaking changes.
- Transport name is `"http"`. `"streamable-http"` is still accepted as an alias; `"sse"` is the legacy transport. Defaults: host `127.0.0.1`, port `8000`, path `/mcp`.
- `FastMCP` exposes `run(...)`, `run_async(...)`, `run_http_async(...)` and `http_app(...)`. There is no `run_streamable_http(...)`.
- Breaking changes from 3.x that affect a scaffold like this one:
  - `httpx` is no longer installed with FastMCP (it uses `httpx2`). Declare the HTTP client your upstream module imports in `pyproject.toml`. `except httpx.*` around FastMCP client calls never matches.
  - `ctx.sample()`, `ctx.sample_step()` and `ctx.list_roots()` are removed, and `FastMCP(sampling_handler=...)` raises `TypeError`. Call the LLM or take paths as tool arguments instead.
  - `ctx.elicit()` requires `response_type` and raises on connections that negotiate protocol `2026-07-28`, which the FastMCP 4 client does by default.
  - That protocol has no session: `ctx.set_state` does not persist between calls and `Middleware.on_initialize` never runs. Do not build tools that depend on per-session state.
  - Removed: tool `serializer=` and `exclude_args=`, `mount(prefix=)` (now `mount(namespace=)`), `import_server` (use `mount`), `FastMCP.as_proxy` (use `create_proxy` from `fastmcp.server`), and the modules `fastmcp.server.proxy` and `fastmcp.server.openapi` (now under `fastmcp.server.providers`).
  - `McpError(ErrorData(...))` raises `TypeError`; use `McpError(code=..., message=...)`.
  - Background tasks moved to the `fastmcp[tasks]` extra.
- If a project must stay on 3.x, use `fastmcp>=3.4.17,<4` (security fixes released together with 4.2.11).
- Upgrade guide: https://gofastmcp.com/docs/getting-started/upgrading/from-fastmcp-3

## Authentication and Network Exposure

Checked on 2026-12-26 with `fastmcp==4.2.11`.

FastMCP defaults to `auth=None`: anyone who can reach the HTTP endpoint can call every tool. A tool that spends a paid upstream key (for example `SERPAPI_API_KEY`) then works as an anonymous proxy for that key.

- Put authentication in front of every such tool before the server listens on anything but loopback. Either configure an auth provider on the server (below), or put an enforcing gateway in front and make it the only network path to the server. FastMCP does not check that a gateway exists.
- `JWTVerifier` validates bearer JWTs issued by your identity provider (signature, expiry, issuer, audience). It also accepts `required_scopes=[...]`.
- `StaticTokenVerifier(tokens={"<token>": {"client_id": "dev", "scopes": []}})` from the same module is for development and tests only; never deploy it.
- Routes added with `@mcp.custom_route(...)` (for example `/health`) are never authenticated. Return static data from them and never call the upstream API there.
- Clients send `Authorization: Bearer <token>`; with the FastMCP client: `Client("http://127.0.0.1:8000/mcp", auth="<token>")`.

`src/<package_name>/server.py`:

```python
import os

from fastmcp import FastMCP
from fastmcp.server.auth.providers.jwt import JWTVerifier


def build_auth() -> JWTVerifier | None:
    """Bearer-token auth from env. None is only acceptable on a loopback bind."""
    jwks_uri = os.getenv("MCP_JWKS_URI")
    if not jwks_uri:
        return None
    issuer = os.getenv("MCP_JWT_ISSUER")
    audience = os.getenv("MCP_JWT_AUDIENCE")
    if not issuer or not audience:
        # JWTVerifier skips a check whose expected value is empty.
        raise RuntimeError("MCP_JWT_ISSUER and MCP_JWT_AUDIENCE must be non-empty")
    return JWTVerifier(jwks_uri=jwks_uri, issuer=issuer, audience=audience)


mcp = FastMCP("<server-name>", auth=build_auth())
```

`run_server.py` (refuses to start unauthenticated on a non-loopback host):

```python
import ipaddress
import os

from <package_name>.server import mcp


def _csv(name: str) -> list[str] | None:
    values = [v.strip() for v in os.getenv(name, "").split(",") if v.strip()]
    return values or None


def _is_loopback(host: str) -> bool:
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def main() -> None:
    host = os.getenv("MCP_HOST", "127.0.0.1")
    if mcp.auth is None and not _is_loopback(host):
        raise SystemExit(
            "Refusing to serve on a non-loopback host without authentication. "
            "Set MCP_JWKS_URI, MCP_JWT_ISSUER and MCP_JWT_AUDIENCE."
        )
    mcp.run(
        transport="http",
        host=host,
        port=int(os.getenv("MCP_PORT", "8000")),
        path="/mcp",
        host_origin_protection=True,
        allowed_hosts=_csv("MCP_ALLOWED_HOSTS"),
        allowed_origins=_csv("MCP_ALLOWED_ORIGINS"),
    )


if __name__ == "__main__":
    main()
```

If an enforcing gateway is the only path to the server, remove that startup check deliberately and say so in the README; do not weaken it with a default.

Host and port:

- The default bind is `127.0.0.1`. Inside a container that is not reachable through a published port, so set `MCP_HOST=0.0.0.0` in the container only. Keep the `127.0.0.1` default for local runs.
- On a non-loopback bind FastMCP switches its `Host`/`Origin` check (DNS-rebinding protection) off unless you ask for it. Keep `host_origin_protection=True` as above; never set it to `False` to make an error go away. `http_app()` also leaves the check off by default, so pass the same three arguments there.
- With the check on, `localhost`, `127.0.0.1`, `::1` and the server's own IP address are always accepted and the port is ignored. Any other name clients use (compose service name, public hostname) must be listed in `MCP_ALLOWED_HOSTS` (comma-separated), otherwise the request gets 421. Browser clients on another origin must be listed in `MCP_ALLOWED_ORIGINS`, otherwise 403. Do not use `*`.
- Publish the port on the host's loopback interface: `docker run --rm -p 127.0.0.1:8000:8000 -e MCP_HOST=0.0.0.0 --env-file .env --read-only --tmpfs /tmp IMAGE`. A plain `-p 8000:8000` publishes on every host interface.
- For remote clients, put a TLS-terminating reverse proxy or gateway in front, keep the container port unpublished or loopback-only, and add the public hostname to `MCP_ALLOWED_HOSTS`.

## Docker Hardening Notes

For the Docker path, prefer:
- multi-stage builds
- non-root runtime user with fixed UID/GID when practical
- `PIP_NO_CACHE_DIR=1`
- minimal runtime packages only
- a read-only runtime invocation plus `tmpfs /tmp` in helper scripts when the service can tolerate it

See `references/serpapi-google-flights-params.md` for a concise parameter set validated during a Google Flights server scaffold.

## Implementation Notes

- Keep secrets out of source; use env vars like `SERPAPI_API_KEY`.
- Never expose a tool that uses such a key without authentication (see "Authentication and Network Exposure").
- Wrap upstream API access in a dedicated client module.
- Raise clear errors for missing env vars and upstream HTTP failures.
- Return a structured subset of the upstream payload plus the raw payload when useful.
- Add a lightweight `health_check` tool.
- Use a multi-stage Docker build and run as non-root.

## Common Pitfalls

- Assuming the host default Python is sufficient for FastMCP
- Guessing FastMCP transport APIs without checking installed signatures
- Copying FastMCP 3.x examples (`ctx.sample`, `mount(prefix=)`, implicit `httpx`) into a FastMCP 4 project
- Serving on `0.0.0.0` or publishing the container port without authentication
- Binding `0.0.0.0` without `host_origin_protection=True`, or turning the check off to silence a 421
- Hardcoding API keys in code or examples
- Claiming Docker verification when Docker is not installed
