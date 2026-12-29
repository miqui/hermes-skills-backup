# AgentCore Memory & Observability

## Table of Contents

- Memory Service
- Observability (AgentCore-Specific)

## Memory Service

Provides conversation state persistence for agents deployed on AgentCore Runtime.

### When to Enable

- Agents that need conversation context across multiple invocations (multi-turn chat)
- Agents that need knowledge from earlier sessions
- NOT needed for stateless per-request agents

### Integration

Your agent code, or the framework integration you use, calls Memory. Runtime does not do this for you.

- **Create**: `aws bedrock-agentcore-control create-memory --name <name> --event-expiry-duration <days> --memory-strategies '[{"semanticMemoryStrategy":{"name":"<strategy-name>"}}]'`. Wait for status `ACTIVE`.
- **Short-term memory**: write each turn with `CreateEvent` (`memoryId`, `actorId`, `sessionId`, `eventTimestamp`, `payload`) and read the history with `ListEvents`.
- **Long-term memory**: the strategies extract records from events in the background. Read them with `RetrieveMemoryRecords` (`memoryId`, `namespace` or `namespacePath`, `searchCriteria`).
- Take `actorId` from the authenticated caller, never from the prompt or the model. Otherwise one user can read another user's memory.
- Set `eventExpiryDuration` to the minimum your use case needs. A longer time keeps sensitive conversation data longer.
- See [AgentCore Memory](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/memory.html) for the current options.

### Common Failures

**Agent forgets earlier turns:**
The code does not write events, or it uses a different `actorId` or `sessionId` when it reads. The runtime session ID and the memory session ID are separate values; pass the same one if you want them to match.

**Events are missing:**
They passed `eventExpiryDuration`. Increase it or handle the missing history in agent logic.

**Long-term records are missing:**
The memory has no strategy, extraction has not finished, or the namespace in the query does not match the strategy's namespace.

## Observability (AgentCore-Specific)

Only the AgentCore-specific parts — agents already know generic OTEL/CloudWatch patterns.

### Required Trace Attributes for Evaluations

This is the key non-obvious requirement. AgentCore Evaluations service reads specific OTEL trace attributes to score agent quality. Without these, Evaluations can't work.

**Required attributes:**

- Agent input (user query)
- Agent output (response)
- Tool calls (which tools were invoked, with inputs/outputs)
- Latency per step

**Instrumentation:**

- Use AWS Distro for OpenTelemetry (ADOT). On AgentCore Runtime, instrument the agent with the ADOT SDK as described in [Get started with observability](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/observability-get-started.html)
- Outside AgentCore Runtime, you MUST use an IAM role (not access keys) for ADOT, for example the ECS task role, EC2 instance profile or pod role
- You MUST NOT hardcode AWS credentials in ADOT configuration
- Configure sampling rate for evaluation (not every invocation needs evaluation)
- Refer to the latest AWS documentation on AgentCore observability OTEL instrumentation for current attribute names and collector configuration

### AgentCore-Specific CloudWatch Metrics

AgentCore publishes these metrics automatically (you don't need to instrument):

| Metric | What It Measures |
|--------|-----------------|
| Invocations | Number of requests |
| Latency | Time from request to the last response token |
| System Errors, User Errors, Throttles | Server errors, client errors, rejected requests |
| Session Count, ActiveSessionCount | New and running sessions |
| CPUUsed-vCPUHours, MemoryUsed-GBHours | Resource use |

Token usage is not in this list. It comes from the instrumented agent, or from the `AWS/Bedrock` model metrics.

**Recommended alarms:**

- Error rate > 5% for 5 minutes
- p99 latency > SLA threshold
- Throttles above zero, or active sessions near the quota

Service metrics are in the `AWS/Bedrock-AgentCore` namespace. Metrics that your instrumented agent sends are in `bedrock-agentcore`. Take the exact metric names and dimensions from `aws cloudwatch list-metrics --namespace "AWS/Bedrock-AgentCore"`, then create alarms:

`aws cloudwatch put-metric-alarm --alarm-name <name> --metric-name <metric> --namespace "AWS/Bedrock-AgentCore" --statistic <Sum|Average> --period 300 --threshold <value> --comparison-operator GreaterThanThreshold --evaluation-periods 3 --dimensions "Name=Resource,Value=<resource-arn>" --alarm-actions "<sns-topic-arn>"`

### Common Failures

**Traces not appearing:**
The agent is not instrumented with ADOT, or CloudWatch Transaction Search is not enabled. Check both.

**Evaluations can't score:**
Missing required trace attributes. Verify instrumentation includes input, output, and tool call attributes.

## Security Considerations

**Encryption:**

- Enable KMS encryption at rest for Memory resources — customer-managed keys preferred for compliance workloads (HIPAA, GDPR)
- Memory data is encrypted in transit via TLS by default — do not disable TLS
- Encrypt CloudWatch Logs log groups receiving trace data with a KMS key

**Sensitive data:**

- Session memory stores conversation history which may contain PII, credentials, or business-sensitive data
- Trace attributes capture user queries and agent responses — treat as sensitive
- You MUST NOT log raw API keys, secrets, or credentials in trace attributes — sanitize tool call inputs before instrumentation
- Configure CloudWatch Logs retention limits — do not retain trace data indefinitely

**IAM — least privilege:**

- Scope Memory permissions to specific actions (for an agent: `bedrock-agentcore:CreateEvent`, `bedrock-agentcore:ListEvents`, `bedrock-agentcore:RetrieveMemoryRecords`) on the memory ARN — avoid `bedrock-agentcore:*`
- Scope CloudWatch permissions to specific alarm and log group ARNs — avoid `cloudwatch:*` or `logs:*`
- Use IAM roles (not IAM users) for all service access

**Alarm notifications:**

- Encrypt SNS topics used for alarm actions with a KMS key
- Restrict SNS topic subscriptions to authorized personnel
- Include `aws:SourceAccount` condition in the SNS topic access policy
