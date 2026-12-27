# AgentCore Registry & Evaluations

## Table of Contents

- AWS Agent Registry
- Evaluations Service

## AWS Agent Registry

Catalog, discover, and govern AI agents and tools across an organization.

The registry is now a separate service with its own namespace. The preview operations in `bedrock-agentcore-control` stopped on October 30, 2026. Use `aws agent-registry-control` to manage records and `aws agent-registry` to search. IAM actions start with `agent-registry:`.

### Governance Workflow

| Mode | Behavior | Use For |
|------|----------|---------|
| **Auto-approve** (`"autoApprovalRules":["APPROVE_ALL"]`) | Submitted records are approved without a review | Development environments (isolated accounts only) |
| **Manual approval** | Records require explicit approval before discovery | Production environments |

Status transitions: `DRAFT` → `PENDING_APPROVAL` → `APPROVED` (or `REJECTED`). Retired records become `DEPRECATED`.

**Common failure**: A record is not found in searches. It is still `DRAFT` because nobody submitted it, or `PENDING_APPROVAL` because nobody approved it.

### Registering Resources

Record types: `MCP`, `AGENT`, `CUSTOM`, `SKILL`, `GATEWAY`, `WEB_BOT`.

1. Create the record: `aws agent-registry-control create-registry-record --registry-id <registry-id> --name <name> --record-type <type> --description "<desc>" --descriptors file://descriptors.json`
2. Submit it: `aws agent-registry-control submit-registry-record-for-approval --registry-id <registry-id> --record-id <record-id>`
3. A reviewer, not the author, decides: `aws agent-registry-control update-registry-record-status --registry-id <registry-id> --record-id <record-id> --status <APPROVED|REJECTED> --status-reason "<reason>"`

### Searching and Discovery

- Approved records: `aws agent-registry search-discoverable-registry-records --search-query "<text>" --registry-ids <registry-id>`
- All records, for administrators: `aws agent-registry-control list-registry-records --registry-id <registry-id>`

See the [AWS Agent Registry documentation](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/registry.html) for the descriptor formats, regions and migration steps.

## Evaluations Service

Automated agent quality assessment using LLM-as-a-Judge.

### Setup Workflow

```
Evaluation Setup:
- [ ] Step 1: Instrument agent with OTEL (see [memory & observability](agentcore-memory-observability.md))
- [ ] Step 2: Create evaluators (built-in or custom)
- [ ] Step 3: Configure online evaluation (sampling rate, data source)
- [ ] Step 4: Monitor scores in CloudWatch
```

### Built-in Evaluators

| Evaluator | What It Measures |
|-----------|-----------------|
| `Builtin.Helpfulness` | Does the response help the user? |
| `Builtin.Faithfulness` | Is the response grounded in provided context? |
| `Builtin.Harmfulness` | Does the response contain harmful content? |

Refer to the latest AWS documentation on AgentCore Evaluations built-in evaluators for the full current list.

### Custom Evaluators

Define your own evaluation criteria:

- Rubric: what constitutes a good/bad response for your use case
- Scoring scale: numeric (1-5) or binary (pass/fail)
- Custom prompt template: the LLM-as-a-Judge prompt

Create custom evaluators: `aws bedrock-agentcore-control create-evaluator --evaluator-name <name> --level <TOOL_CALL|TRACE|SESSION> --evaluator-config '{"llmAsAJudge":{"instructions":"<criteria with placeholders>","ratingScale":{"numerical":[{"value":1,"label":"Poor","definition":"<when to give 1>"},{"value":5,"label":"Excellent","definition":"<when to give 5>"}]},"modelConfig":{"bedrockEvaluatorModelConfig":{"modelId":"<judge-model-id>"}}}}'`

### Online vs On-Demand Evaluation

| Type | When | Use For |
|------|------|---------|
| **Online** | Continuous, samples production traffic | Monitoring quality over time |
| **On-demand** | Batch, against a test dataset | Regression testing, A/B comparison |

**Online evaluation constraints:**

- Configure sampling rate — evaluating every invocation is expensive (each evaluation is a model invocation)
- Start with 5-10% sampling, increase if quality issues detected
- Data source: which OTEL traces to evaluate

### Monitoring Scores

- Evaluation scores publish to CloudWatch automatically
- Create alarms for quality degradation: score drops below threshold
- Investigate low-scoring sessions: trace → evaluation result → root cause
- Create quality alarms. Metrics from AgentCore are in the `AWS/Bedrock-AgentCore` or `bedrock-agentcore` namespace; find the evaluation metric with `aws cloudwatch list-metrics --namespace <namespace>` (names are case-sensitive):

  `aws cloudwatch put-metric-alarm --alarm-name <name> --metric-name <metric> --namespace "<namespace>" --statistic Average --period 300 --threshold <value> --comparison-operator LessThanThreshold --evaluation-periods 3 --alarm-actions "<sns-topic-arn>"`

## Security Considerations

**Registry access control:**

- You MUST use least-privilege IAM policies — separate read (`agent-registry:ListRegistryRecords`), write (`agent-registry:CreateRegistryRecord`) and approve (`agent-registry:UpdateRegistryRecordStatus`) permissions. Avoid `agent-registry:*` and `bedrock-agentcore:*`
- You MUST use IAM roles (not IAM users) for programmatic registry access
- You SHOULD add `aws:SourceArn` and `aws:SourceAccount` conditions to resource policies on registry resources
- You MUST restrict auto-approve governance mode to isolated development accounts — use manual approval in shared or production environments

**Evaluation data protection:**

- OTEL traces sent to evaluations contain user queries, agent responses, and tool call parameters — these may include PII
- You MUST ensure OTEL trace data is encrypted in transit (TLS) and at rest
- You SHOULD implement PII scrubbing in OTEL instrumentation before traces reach the evaluation service
- You MUST restrict access to evaluation results to authorized personnel only
- Encrypt CloudWatch log groups storing evaluation results with KMS

**Monitoring security:**

- You MUST encrypt SNS topics used for alarm actions with KMS
- You MUST validate that SNS topic subscribers are authorized to receive evaluation data
- You MUST enable CloudTrail for the `agent-registry` and `bedrock-agentcore` API calls — tracks who registered resources, who approved/rejected records, and who modified evaluations

- Refer to the latest AWS documentation on Bedrock AgentCore security best practices.
