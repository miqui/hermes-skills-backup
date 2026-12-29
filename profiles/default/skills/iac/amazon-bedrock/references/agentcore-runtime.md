# AgentCore Runtime — Protocol Selection & Deployment

## Table of Contents

- Protocol Selection Guide
- Container Contract
- Deployment Workflow
- Agent Lifecycle Models
- Scaling
- Security Considerations

## Protocol Selection Guide

AgentCore Runtime supports 4 protocols. You MUST select before building the container — each has a different contract.

| Protocol | Container Contract | Best For |
|----------|-------------------|----------|
| **HTTP** | `POST /invocations`, health: `GET /ping`, optional `/ws`, port 8080, JSON or SSE response | Existing web frameworks (FastAPI, Express, Flask). Simple request-response agents. |
| **MCP** | `POST /mcp`, Streamable HTTP transport, port 8000 | Tool-centric agents exposing capabilities as MCP tools. MCP ecosystem integration. |
| **A2A** | JSON-RPC `POST /`, Agent Card: `/.well-known/agent-card.json`, health: `GET /ping`, port 9000 | Multi-agent systems with direct agent-to-agent communication. |
| **AG-UI** | `POST /invocations` (SSE event stream), health: `GET /ping`, optional `/ws`, port 8080 | Frontend-connected agents with real-time UI updates. Chat interfaces. |

**Decision guide:**

| Question | Answer → Protocol |
|----------|------------------|
| Existing REST API or web framework? | HTTP |
| Agent provides tools to other agents? | MCP |
| Agents communicate directly with each other? | A2A |
| Agent streams results to a UI? | AG-UI |
| Not sure? | Start with HTTP — simplest, most familiar |

Refer to the latest AWS documentation on AgentCore Runtime protocols for current specifications.

## Container Contract

Requirements that apply to ALL protocols:

| Requirement | Detail |
|-------------|--------|
| **Architecture** | Must match the runtime. ARM64 (Graviton) is the default. x86_64 needs platform version V2 and works in some regions only. Immutable after creation |
| **Health check** | Protocol-specific endpoint (see table above) |
| **Port** | 8080 for HTTP and AG-UI, 8000 for MCP, 9000 for A2A. Configurable in `--protocol-configuration` |
| **Startup** | Must signal readiness within timeout |
| **Logging** | stdout/stderr → CloudWatch automatically |
| **Shutdown** | Handle SIGTERM for graceful shutdown |
| **Environment** | Credentials come from the execution role. Pass other settings with `--environment-variables` |

See [container build procedure](agentcore-runtime-container-build.md) for the full build workflow with Dockerfile examples.

## Deployment Workflow

```
Deployment Progress:
- [ ] Step 1: Select protocol (see guide above)
- [ ] Step 2: Build ARM64 container — see [container build procedure](agentcore-runtime-container-build.md)
- [ ] Step 3: Push to ECR
- [ ] Step 4: Create Runtime: `aws bedrock-agentcore-control create-agent-runtime --agent-runtime-name <name> --agent-runtime-artifact '{"containerConfiguration":{"containerUri":"<ecr-uri>"}}' --role-arn <role-arn> --network-configuration '...' --authorizer-configuration '...' --protocol-configuration '{"serverProtocol":"<PROTOCOL>"}'` — where `<PROTOCOL>` is `HTTP`, `MCP`, `A2A`, or `AGUI` matching your Step 1 selection (note: AG-UI in the selection guide maps to API value `AGUI`). For `--network-configuration` and `--authorizer-configuration`, see the Security Considerations section below.
- [ ] Step 5: Use the `DEFAULT` endpoint that AgentCore creates with the runtime, or create a named one to pin a version: `aws bedrock-agentcore-control create-agent-runtime-endpoint --agent-runtime-id <id-from-step-4> --name <endpoint-name>`
- [ ] Step 6: Wait for endpoint status `READY` — the runtime is not invocable until the endpoint is active
- [ ] Step 7: Verify health check passes: `aws bedrock-agentcore-control get-agent-runtime-endpoint --agent-runtime-id <id> --endpoint-name <endpoint-name>` — confirm status is `READY`, then send a test request with `aws bedrock-agentcore invoke-agent-runtime`
```

**Constraints:**

- You MUST select the protocol BEFORE building the container (Step 1 before Step 2)
- You MUST build the image for the runtime's CPU architecture (ARM64 by default) — see [container build procedure](agentcore-runtime-container-build.md)
- You MUST verify the endpoint status and a test request after deployment
- For updates: `update-agent-runtime` creates a new version. `DEFAULT` moves to it automatically; a named endpoint stays on its version until you run `update-agent-runtime-endpoint`
- For rollback: point the named endpoint at the earlier version with `update-agent-runtime-endpoint --agent-runtime-version <version>`

## Agent Lifecycle Models

| Model | State | Memory Service | Use When |
|-------|-------|---------------|----------|
| Per-request | Stateless — new session ID per request | Not needed | Simple Q&A, stateless tools |
| Per-session | Session state lasts until the session ends (idle timeout or maximum lifetime) | Needed for state that must outlive the session | Multi-turn chat, context accumulation |

Per-session agents use the Memory service for state that must survive the session. See [memory & observability](agentcore-memory-observability.md).

## Scaling

- With the default microVM compute, AgentCore scales with the number of sessions. There is no minimum or maximum instance setting
- Set the idle timeout and maximum session lifetime with `--lifecycle-configuration '{"idleRuntimeSessionTimeout":<seconds>,"maxLifetime":<seconds>}'`
- Cold start: the first request of a new session has higher latency
- Refer to the latest AWS documentation on AgentCore Runtime scaling for current configuration options

## Security Considerations

**IAM and access control:**

- The `--role-arn` in `create-agent-runtime` defines what AWS resources the agent can access — scope to least-privilege permissions
- You MUST use IAM roles (not IAM users) for the runtime execution role
- Include `aws:SourceArn` and `aws:SourceAccount` conditions in the execution role trust policy to prevent confused deputy
- Separate runtime roles per agent — do not share a single role across multiple agents with different access needs

**Network security:**

- AgentCore terminates TLS at the load balancer — containers receive plaintext HTTP internally
- You MUST NOT expose container ports directly to the internet — all traffic must route through AgentCore
- Use VPC configuration in `--network-configuration` to restrict network access to required resources only
- You SHOULD use VPC mode (`"networkMode":"VPC"`) for production workloads so that the agent can reach only the networks you allow. The network mode controls the agent's own connections. Inbound calls always need IAM or a JWT

**Authentication:**

- Inbound calls use IAM SigV4 by default. Give `bedrock-agentcore:InvokeAgentRuntime` only to the callers that need it, on the runtime ARN
- To accept OAuth tokens instead, set a JWT authorizer with `--authorizer-configuration` and restrict `allowedAudience`, `allowedClients` or `allowedScopes`. A runtime supports one of the two methods at a time

**Secrets and environment variables:**

- You MUST NOT put secrets, API keys, or credentials in `--environment-variables` — these are visible in the runtime configuration via `get-agent-runtime`
- Use AWS Secrets Manager for secrets and reference them at runtime from your agent code
- Use `--environment-variables` only for non-sensitive configuration (feature flags, region overrides, log levels)

**Logging and sensitive data:**

- Container stdout and stderr go to CloudWatch, and traces can hold prompts and responses — these may contain PII
- You MUST encrypt the CloudWatch log group with a KMS key: `aws logs associate-kms-key --log-group-name /aws/bedrock-agentcore/runtimes/<agent-id>-<endpoint-name> --kms-key-id <kms-key-arn>`
- Configure CloudWatch Logs retention limits — do not retain logs indefinitely
- You MUST NOT log secrets or credentials in agent output

**Monitoring:**

- Enable CloudTrail for all `bedrock-agentcore-control` API calls to audit runtime creation, updates, and deletions
- Monitor runtime health via CloudWatch: service metrics are in the `AWS/Bedrock-AgentCore` namespace. List them with `aws cloudwatch list-metrics --namespace "AWS/Bedrock-AgentCore"`
- Configure alarms for error rates and latency degradation

- Refer to the latest AWS documentation on Bedrock AgentCore security best practices
