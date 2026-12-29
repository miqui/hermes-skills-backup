# Cross-Generation Claude Model Migration on Bedrock

Migration checklist for upgrading between Claude model generations on Bedrock. Claude Sonnet 4.5 (end of life April 8, 2027) and Opus 4.5 (May 23, 2027) are Legacy on Bedrock, so plan the move. Dates are on the [model lifecycle](https://docs.aws.amazon.com/bedrock/latest/userguide/model-lifecycle.html) page. Each generation introduces breaking changes that fail silently or with unclear errors.

## Table of Contents

- [Claude 4.5 to 4.6 Migration](#claude-45-to-46-migration)
- [Claude 4.6 to 4.7 Migration](#claude-46-to-47-migration)
- [Claude 4.7 to 5.x Migration](#claude-47-to-5x-migration)
- [Failover Configuration](#failover-configuration)
- [Prompt Caching Across Generations](#prompt-caching-across-generations)

## Claude 4.5 to 4.6 Migration

### Breaking Changes

| Change | 4.5 Behavior | 4.6 Behavior | Impact |
|--------|-------------|-------------|--------|
| **Prefill** | Supported | Hard 400 error | MUST remove all prefill before switching. Use structured outputs or system prompt instructions instead. |
| **Structured outputs** | `output_format` param | `output_config.format` param (old name deprecated) | Update param name, or use `tool_use` for structured output (works on both). On Bedrock Converse API: `outputConfig.textFormat`. |
| **Thinking config** | `thinking: {type: "enabled", budget_tokens: N}` | `thinking: {type: "adaptive"}` | Failover logic MUST swap the config (not just strip it) to maintain thinking on both sides. |
| **Effort parameter** | Works on Opus 4.5 only. Errors on Sonnet 4.5 and Haiku 4.5. | GA on Opus 4.6 and Sonnet 4.6. There is no Haiku 4.6 | Failover to 4.5 Sonnet/Haiku MUST strip the effort parameter. |
| **Context window** | 200K tokens (Sonnet 4.5 1M deprecated April 30, 2026) | 1M tokens (GA) | Prompts sized for 1M WILL fail on 4.5 failover. This is the biggest silent risk. |
| **Cache thresholds** | Sonnet 4.5: 1,024 tokens. Opus 4.5: 4,096. | Sonnet 4.6: 1,024 tokens. Opus 4.6: 4,096. | No change between 4.5 and 4.6. Check again for other targets. |

### Migration Steps

1. **Remove prefill** from all requests. Replace with structured outputs or system prompt instructions.
2. **Update structured output params** — switch to `output_config.format` or use `tool_use` for cross-generation compatibility.
3. **Update thinking config** — change `{type: "enabled", budget_tokens: N}` to `{type: "adaptive"}`.
4. **Test effort parameter** — works on Opus 4.6 and Sonnet 4.6. If using failover to 4.5, strip effort for Sonnet/Haiku 4.5.
5. **Verify prompt size** — if using >200K context, ensure failover targets also support it or add truncation logic.
6. **Verify cache thresholds** — the minimum differs by model, see [prompt-caching.md](prompt-caching.md).
7. **Update model IDs** — e.g., `us.anthropic.claude-sonnet-4-5-20250929-v1:0` to `us.anthropic.claude-sonnet-4-6`.

## Claude 4.6 to 4.7 Migration

Opus 4.7 is available. Key changes:

- **Endpoint**: Use `bedrock-runtime` (same as 4.6). Model ID: `us.anthropic.claude-opus-4-7` or `global.anthropic.claude-opus-4-7`.
- **Thinking**: Only `{type: "adaptive"}`. `{type: "enabled", budget_tokens: N}` returns a 400 error. Thinking text is left out of the response unless you set `display: "summarized"`.
- **Sampling**: Requests that set `temperature`, `top_p` or `top_k` to a non-default value return a 400 error. Remove them, also from `inferenceConfig`.
- **Token counts**: The tokenizer changed, so the same text can use more tokens. Measure again before you set `maxTokens`, budgets and quotas.
- **Context window**: 1M (same as 4.6).
- **Cache thresholds**: 4,096 tokens (same as Opus 4.6).

The API contract is not the same as 4.6. Fix the thinking and sampling parameters first, then test output quality and check quota and pricing.

## Claude 4.7 to 5.x Migration

Current Bedrock IDs include `anthropic.claude-opus-5-6`, `anthropic.claude-sonnet-5-6` and `anthropic.claude-haiku-5-5`, called through an inference profile such as `us.` or `global.`. Before you switch:

- Read the [migration guide](https://platform.claude.com/docs/en/about-claude/models/migration-guide) for the target model and its Bedrock model card. Some models, such as Opus 5.6, need the account's data retention mode set to `aws_review`, which lets AWS keep inputs and outputs for up to 30 days. Get approval for this before you use sensitive data.
- Expect more than a model ID change. For example, on Opus 5.6 thinking is always on, a tool call cannot be forced, and the default effort is lower. Thinking tokens count toward `maxTokens`, so a small limit can end the response before any text.
- Recalculate quotas. Output tokens use 10x quota on these models, compared with 5x on Opus 4.7 and Sonnet 4.6, and the maximum output is 128K.
- Check the [cache minimums](prompt-caching.md#minimum-token-thresholds). Most are lower.

## Failover Configuration

When running multi-model routing (LiteLLM, custom AI gateways), failover between Claude generations requires config translation:

```
Primary: Claude Sonnet 4.6
  thinking: {type: "adaptive"}
  effort: "high"
  output_config: {format: ...}
  context_window: 1M

Fallback: Claude Sonnet 4.5
  thinking: {type: "enabled", budget_tokens: 10000}
  effort: STRIP (errors on Sonnet 4.5)
  output_format: ...  (not output_config)
  context_window: 200K (truncate if needed)
  prefill: must already be removed
```

Most AI gateways (LiteLLM, custom routers) handle param translation automatically. Verify your gateway supports Claude generation-specific config mapping.

## Prompt Caching Across Generations

Cache keys are model-specific. Cross-generation failover ALWAYS results in a cache miss on the fallback model. This impacts both latency (cold cache on failover) and cost (cache write charges on both models).

If using failover with prompt caching, account for:

- Double cache write cost during failover events
- Higher latency on the first request to the fallback model
- Different minimum token thresholds per generation (see [prompt-caching.md](prompt-caching.md))
