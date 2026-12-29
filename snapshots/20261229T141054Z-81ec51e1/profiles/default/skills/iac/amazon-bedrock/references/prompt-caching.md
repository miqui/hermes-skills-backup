# Prompt Caching on Amazon Bedrock

Prompt caching stores frequently used input content so subsequent requests can reuse it, reducing latency by up to 85% and costs by up to 90%. Cache reads do not count toward Bedrock token quotas.

## Table of Contents

- [Two Approaches](#two-approaches)
- [Setup Workflow](#setup-workflow)
- [Key Concepts](#key-concepts)
- [Minimum Token Thresholds](#minimum-token-thresholds)
- [Why Isn't My Cache Working?](#why-isnt-my-cache-working)
- [Debug Workflow](#debug-workflow)
- [Break-Even Analysis](#break-even-analysis)
- [Preventing Cache Fragmentation](#preventing-cache-fragmentation)

## Two Approaches

**Simplified** (Claude models only): A single `cachePoint` marker; Bedrock checks ~20 preceding blocks automatically. First request shows `cacheWriteInputTokens > 0`; subsequent identical requests show `cacheReadInputTokens > 0`.

**Explicit** (all supported models): Place multiple `cachePoint` markers at specific positions. Supports mixed TTL (1h + 5min) for different content sections.

## Setup Workflow

### 1. Choose Strategy

Ask the developer which approach fits. Simplified is recommended for Claude-only workloads. Explicit is required for Nova models or mixed-TTL scenarios.

### 2. Fetch Implementation Guidance

Before giving implementation advice, fetch the latest from the aws-samples repo:

- Use context7 MCP to query `amazon-bedrock-samples` for prompt caching docs
- Fallback: fetch `https://raw.githubusercontent.com/aws-samples/amazon-bedrock-samples/main/introduction-to-bedrock/prompt-caching/README.md`
- Key directories: `converse_api/` (recommended), `invoke_model_api/` (provider-specific)

### 3. Configure TTL

| TTL | Supported Models | Use Case |
|-----|-----------------|----------|
| 5 min (default) | All supported models | Dynamic content, short conversations |
| 1 hour | Claude models from 4.5 (see the [supported models table](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-caching.html)). Not Nova | System prompts, reference docs |

When mixing TTLs, longer durations MUST precede shorter ones.

### 4. Validate

Send the same request twice and compare the counters. This makes two billed model calls.

```python
import boto3

client = boto3.client("bedrock-runtime", region_name="<REGION>")
system = [
    {"text": open("system-prompt.txt").read()},  # longer than the model's minimum
    {"cachePoint": {"type": "default"}},
]
for attempt in ("first", "second"):
    usage = client.converse(
        modelId="<MODEL_ID>",
        system=system,
        messages=[{"role": "user", "content": [{"text": "Reply with OK."}]}],
        inferenceConfig={"maxTokens": 16},
    )["usage"]
    print(attempt, "write:", usage.get("cacheWriteInputTokens"), "read:", usage.get("cacheReadInputTokens"))
```

Confirm cache write on first request and cache read on second. If an earlier run already filled the cache, both show a read.

## Key Concepts

The `cachePoint` is a standalone content block placed **after** the content to cache: `{"cachePoint": {"type": "default"}}`. For 1-hour TTL, add `"ttl": "1h"`.

Cache metrics in the Converse API `usage` object:

- `cacheWriteInputTokens > 0`: Cache populated (first request or expired)
- `cacheReadInputTokens > 0`: Cache hit (subsequent requests within TTL)
- Both zero: Below threshold or unsupported model

For InvokeModel (Anthropic format): `cache_creation_input_tokens` and `cache_read_input_tokens`.

**Good candidates:** System prompts, few-shot examples, reference docs, tool definitions, long code files.
**Poor candidates:** Per-request user messages, dynamic context, content below the token threshold.

## Minimum Token Thresholds

Content before a cache point must meet the model's minimum. Below threshold = silently ignored.

| Model | Minimum Tokens |
|-------|---------------|
| Claude Opus 5, 5.5, 5.6 / Sonnet 5.5, 5.6 / Haiku 5.5 / Fable 5, 5.1, 5.2 | 512 |
| Claude Opus 4.8 / Sonnet 5 / Sonnet 4.6 | 1,024 |
| Claude Opus 4.7 / Opus 4.6 / Opus 4.5 / Haiku 4.5 | 4,096 |
| Amazon Nova Pro / Lite / Micro / Nova 2 Lite | about 1,000 (maximum 20K cached tokens) |

Check the [current table](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-caching.html) for other models.

## Why Isn't My Cache Working?

Caching fails silently. Checklist:

1. **Model not supported?** Silently ignored for unsupported models.
2. **Below minimum threshold?** Cache point ignored if content is too short. An unsupported `ttl` value is different: it can return a `ValidationException`.
3. **Content not identical?** Cache keys use exact byte-for-byte prefix match. Invalidators: timestamps in system prompts, whitespace differences, reordered JSON keys, session tokens before the cache point.
4. **TTL expired?** Default is 5 minutes. After expiry, next request is a cache write.
5. **Cache point misplaced?** Must be a separate content block placed **after** the content to cache.

## Debug Workflow

1. Check that the model is in the supported models table and note its minimum tokens and TTL.
2. Run the script from [Validate](#4-validate). Both counters zero: unsupported model or too few tokens. Two writes and no read: the prefix changed or the TTL expired.
3. In the application, log a SHA-256 hash of everything before the cache point. If the hash changes between requests, see [Preventing Cache Fragmentation](#preventing-cache-fragmentation).
4. Compare the number of requests in each TTL window with [Break-Even Analysis](#break-even-analysis).

**After diagnosis:** Recommend simplified vs explicit caching for their model, 5-min vs 1-hour TTL for their request pattern, and whether caching is cost-effective.

## Break-Even Analysis

This table assumes the 5-minute TTL with cache writes that cost **25% more** than standard input tokens and reads that cost **90% less**. Rates differ by model and TTL, so check [Bedrock pricing](https://aws.amazon.com/bedrock/pricing/).

| Requests per TTL Window | Savings |
|------------------------|---------|
| 1 (write only) | **-25% (costs MORE)** |
| 2 | 32% |
| 5 | 67% |
| 10 | 78% |

You need at least **2 requests within the TTL window** to break even. For single-use content, do NOT enable caching.

## Preventing Cache Fragmentation

Cache fragmentation = "static" content varies between requests. Fixes:

- Move timestamps and session IDs AFTER the cache point
- Separate static content from dynamic user context
- Use sorted JSON keys, consistent whitespace, fixed-format strings
