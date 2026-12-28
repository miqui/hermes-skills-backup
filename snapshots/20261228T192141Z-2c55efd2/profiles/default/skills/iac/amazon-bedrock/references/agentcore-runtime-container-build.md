# AgentCore Runtime — Container Build Procedure

## Table of Contents

- Overview
- Parameters
- Steps: Verify Protocol, Write Dockerfile, Write Application Entry Point, Build and Push to ECR, Verify Image
- Security Considerations

## Overview

Deterministic procedure for building a container image that meets
AgentCore Runtime's container contract and pushing it to ECR. Each protocol
has a different container contract — you MUST select the protocol before
building.

## Parameters

- **protocol** (required): `http` | `mcp` | `a2a` | `ag-ui` — see [runtime reference](agentcore-runtime.md) for selection guide
- **framework** (optional): `fastapi` | `express` | `flask` | `custom`
- **ecr_repo** (required): ECR repository URI

**Constraints for parameter acquisition:**

- You MUST ask for all required parameters (`protocol`, `ecr_repo`) upfront in a single prompt
- You MUST confirm successful acquisition before proceeding to Step 1
- You SHOULD ask about the optional `framework` parameter in the same prompt

## Steps

**General constraints:**

- You MUST present an overview of the steps before starting
- You MUST explain to the user what step is being executed and why before running each command
- You MUST respect the user's decision to abort at any point
- You MUST confirm the protocol choice before building the container (changing protocol requires rebuilding)

### 1. Verify Protocol and Container Contract

**Constraints:**

- You MUST verify Docker is available and supports buildx for ARM64 builds: `docker buildx version`
- You MUST verify the AWS CLI is available for ECR authentication: `aws --version`
- You MUST inform the user about any missing tools and ask if they want to proceed
- You MUST confirm the protocol with the user before writing the Dockerfile
- Each protocol has a different contract:

| Protocol | Health Endpoint | Port | Key Requirement |
|----------|----------------|------|-----------------|
| HTTP | `/ping` | 8080 | `POST /invocations`, JSON or SSE response |
| MCP | `/ping` (recommended) | 8000 | `POST /mcp`, Streamable HTTP transport, stateless |
| A2A | `/ping` | 9000 | JSON-RPC at `POST /`, Agent Card at `/.well-known/agent-card.json` |
| AG-UI | `/ping` | 8080 | SSE event stream via `/invocations`, health via `/ping` |

- You MUST NOT mix protocol contracts — the port and the main path differ by protocol
- `/ping` returns `{"status": "Healthy"}`, or `HealthyBusy` while background work is running

### 2. Write Dockerfile

**Constraints:**

- You MUST build for the CPU architecture of the runtime. ARM64 is the default. x86_64 (`linux/amd64`) needs a runtime on platform version V2.
- You MUST use multi-stage build to minimize image size
- You MUST expose the port of the protocol (8080 HTTP and AG-UI, 8000 MCP, 9000 A2A)
- You SHOULD use a currently supported Python or Node.js slim image as base

**Example Dockerfile (HTTP/FastAPI):**

```dockerfile
FROM --platform=linux/arm64 python:3.12.4-slim AS builder
WORKDIR /app
RUN python -m venv /app/.venv
ENV PATH="/app/.venv/bin:$PATH"
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

FROM --platform=linux/arm64 python:3.12.4-slim
RUN useradd -r -u 1001 appuser
WORKDIR /app
COPY --from=builder /app /app
ENV PATH="/app/.venv/bin:$PATH"
USER appuser
EXPOSE 8080
# Binds to 0.0.0.0 for AgentCore internal routing. Do NOT expose directly to the internet.
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
```

### 3. Write Application Entry Point

**Constraints:**

- You MUST implement the health check endpoint for the selected protocol
- You MUST handle SIGTERM for graceful shutdown
- You MUST log to stdout/stderr (AgentCore routes to CloudWatch)

**HTTP (FastAPI) example:**

> **Note:** These examples omit authentication because AgentCore handles auth at the platform layer. If running outside AgentCore (e.g., local testing), you MUST add authentication middleware before exposing to any network.

```python
from fastapi import FastAPI

app = FastAPI()

@app.get("/ping")
async def ping():
    return {"status": "Healthy"}

@app.post("/invocations")
async def invocations(payload: dict):
    # Agent logic here
    return {"response": "..."}
```

`uvicorn` handles SIGTERM and finishes open requests. Put cleanup code in a FastAPI `lifespan` function.

**MCP example (`mcp` 2.x):**

```python
from mcp.server.mcpserver import MCPServer
from starlette.requests import Request
from starlette.responses import JSONResponse

mcp = MCPServer("my-agent")

@mcp.custom_route("/ping", methods=["GET"])
async def ping(_: Request) -> JSONResponse:
    return JSONResponse({"status": "Healthy"})

@mcp.tool()
def my_tool(query: str) -> str:
    """Tool description for discovery."""
    return "result"

if __name__ == "__main__":
    # Serves /mcp with the Streamable HTTP transport on the port AgentCore expects
    mcp.run(transport="streamable-http", host="0.0.0.0", port=8000, stateless_http=True)
```

In `mcp` 1.x the class was `mcp.server.fastmcp.FastMCP`. That import fails in 2.x.

**A2A:** Do not write the protocol by hand. Use a framework that serves the JSON-RPC endpoint and the Agent Card, for example Strands `A2AServer`. See `templates/a2a-server-template.py` in the `aws-agentic-ai` skill. Serve on port 9000 at `/`, and add `GET /ping`.

**AG-UI example (minimal contract):**

```python
import json

from fastapi import FastAPI
from fastapi.responses import StreamingResponse

app = FastAPI()

@app.get("/ping")
async def ping():
    return {"status": "Healthy"}

@app.post("/invocations")
async def invocations(run: dict):
    ids = {"threadId": run["threadId"], "runId": run["runId"]}
    events = [
        {"type": "RUN_STARTED", **ids},
        {"type": "TEXT_MESSAGE_START", "messageId": "msg-1", "role": "assistant"},
        {"type": "TEXT_MESSAGE_CONTENT", "messageId": "msg-1", "delta": "response"},
        {"type": "TEXT_MESSAGE_END", "messageId": "msg-1"},
        {"type": "RUN_FINISHED", **ids},
    ]

    async def event_stream():
        for event in events:
            yield f"data: {json.dumps(event)}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")
```

Refer to the AgentCore documentation for the [HTTP](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-http-protocol-contract.html), [MCP](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-mcp-protocol-contract.html), [A2A](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-a2a-protocol-contract.html) and [AG-UI](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-agui-protocol-contract.html) contracts.

### 4. Build and Push to ECR

**Constraints:**

- You MUST build for the runtime's architecture, for example ARM64: `docker buildx build --platform linux/arm64 --load -t <tag> .`
- You MUST authenticate to ECR before pushing:

  ```bash
  aws ecr get-login-password --region <region> | docker login --username AWS --password-stdin <account>.dkr.ecr.<region>.amazonaws.com
  ```

- You MUST push a unique version tag and deploy that tag, not `latest`, so that rollback is possible:

  ```bash
  docker tag <image> <ecr_repo>:v1.0.0
  docker push <ecr_repo>:v1.0.0
  ```

### 5. Verify Image

**Constraints:**

- You MUST verify that the image architecture matches the runtime (`arm64` by default):

  ```bash
  docker inspect --format '{{.Architecture}}' <image>
  ```

- You SHOULD test locally before deploying to AgentCore:

  ```bash
  # Port: 8080 for HTTP and AG-UI, 8000 for MCP, 9000 for A2A.
  # 127.0.0.1 keeps the unauthenticated container off your network.
  docker run --rm --platform linux/arm64 -p 127.0.0.1:8080:8080 <image>
  curl http://127.0.0.1:8080/ping
  ```

- If the health check fails locally, fix it before deploying

## Security Considerations

**Authentication and network exposure:**

- AgentCore authenticates requests at the platform layer before they reach your container — the code examples omit auth because AgentCore handles it
- You MUST NOT expose this container directly to the internet without adding your own authentication layer
- For local testing without Docker, bind to `127.0.0.1` instead of `0.0.0.0` to prevent network exposure: `uvicorn main:app --host 127.0.0.1 --port 8080`
- The Dockerfile uses `--host 0.0.0.0` because AgentCore routes traffic to the container internally — do NOT expose port 8080 directly

**Transport security:**

- AgentCore terminates TLS at the load balancer — your container receives plaintext HTTP over the internal network
- You MUST NOT expose the container port directly to the internet — all external traffic must route through AgentCore
- If deploying outside AgentCore, you MUST configure TLS (use ACM for certificate management)

**Input validation:**

- You MUST validate and sanitize all input before processing — use Pydantic models or equivalent schema validation
- You MUST set maximum request body size limits to prevent denial-of-service
- You MUST handle malformed input gracefully with appropriate error responses
- You SHOULD include security headers in HTTP responses: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Cache-Control: no-store`

**Container image security:**

- You MUST NOT bake secrets, API keys, or credentials into the Docker image — use Secrets Manager at runtime for secrets; use environment variables only for non-sensitive configuration (for example AWS_REGION)
- You MUST run the container as a non-root user (the example Dockerfile uses `USER appuser` — do not remove this)
- You MUST use multi-stage builds to exclude build-time dependencies (compilers, pip cache, dev packages) from the final image
- You SHOULD pin the base image by digest (`python:3.12-slim@sha256:<digest>`), because tags can be moved, and update the digest regularly for security fixes
- You SHOULD enable ECR image scanning: `aws ecr put-image-scanning-configuration --repository-name <repo> --image-scanning-configuration scanOnPush=true`

**ECR access control:**

- Scope ECR push permissions to the specific repository ARN — avoid `ecr:*` on `Resource: "*"`
- The ECR login token from `get-login-password` is ephemeral (12 hours) — do not store or share it
- You MUST NOT log the ECR login token in agent output

**Runtime security:**

- Let the AWS SDK find the execution role credentials. Do not set `AWS_ACCESS_KEY_ID` or similar variables yourself
- Log to stdout/stderr only — AgentCore routes to CloudWatch
- You MUST NOT log request or response bodies that may contain PII or sensitive model inputs/outputs
- Handle SIGTERM for graceful shutdown to avoid data loss during scaling events
- Enable CloudTrail logging for ECR API calls to audit image push/pull activity
- Refer to the latest AWS documentation on ECR security best practices and Bedrock security best practices
