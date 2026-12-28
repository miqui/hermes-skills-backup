# API Evaluation

Guide to evaluating OpenAI, Anthropic, and other API-based language models. Checked against lm-eval 0.4.13.

## Overview

The harness calls APIs through the `TemplateAPI` interface. It covers:
- OpenAI chat models
- Anthropic chat models
- Local OpenAI-compatible servers
- Custom API endpoints

Install the API dependencies first:

```bash
pip install "lm-eval[api]"
```

**Two rules decide what works:**

1. **Chat endpoints return no prompt logprobs.** They run only `generate_until` tasks, such as `gsm8k`, `ifeval` and `mmlu_generative`. Multiple-choice tasks such as `mmlu`, `hellaswag`, `arc_challenge` and `truthfulqa_mc2` stop with `NotImplementedError`.
2. **Chat models need `--apply_chat_template`.** Without it the request is not in message format and the run stops.

## Supported API Models

| Provider | Model type | Request types |
|----------|------------|---------------|
| OpenAI (chat) | `openai-chat-completions` | `generate_until` only |
| Anthropic (chat) | `anthropic-chat` (alias `anthropic-chat-completions`) | `generate_until` only |
| Local server, chat endpoint | `local-chat-completions` | `generate_until` only |
| Local server, completions endpoint | `local-completions` | All, if the server returns prompt logprobs (`echo` with `logprobs`) |

Two older types are still registered but have no hosted model left:
- `openai-completions` computes logprobs only for `davinci-002` and `babbage-002`, which OpenAI shut down on September 28, 2026.
- `anthropic-completions` was written for Claude 2, which Anthropic retired in July 2025.

For logprob-based tasks, use an open model with `hf`, `vllm` or `local-completions`.

## OpenAI Models

Set `OPENAI_API_KEY` in the environment. Do not put keys in `--model_args`: arguments are visible in shell history and process lists.

```bash
lm_eval --model openai-chat-completions \
  --model_args model=gpt-5.4-mini,num_concurrent=5 \
  --tasks gsm8k \
  --apply_chat_template \
  --limit 20 \
  --log_samples --output_path results/
```

**Reasoning models**: when the model name contains `5`, `o1`, `o3` or `o4`, the harness drops `stop` and sends `temperature=1`. Other names get `temperature=0` and `stop`. If the API rejects those parameters for your model, override `_create_payload` (see Custom API Implementation).

Check the model against https://developers.openai.com/api/docs/deprecations before a long run.

## Anthropic Models

Set `ANTHROPIC_API_KEY` in the environment.

```bash
lm_eval --model anthropic-chat \
  --model_args model=claude-haiku-4-5-20251001,num_concurrent=5 \
  --tasks gsm8k \
  --apply_chat_template \
  --limit 20 \
  --log_samples --output_path results/
```

**Model support**: `anthropic-chat` always sends `temperature` (0 by default) and expects only text blocks in the answer. Claude Opus 4.7 and later models reject a non-default temperature with a 400 error, so this model type works with Claude Haiku 4.5, Sonnet 4.6 and Opus 4.6. For newer models, use a subclass:

```python
# claude_eval.py
from lm_eval.__main__ import cli_evaluate
from lm_eval.api.registry import register_model
from lm_eval.models.anthropic_llms import AnthropicChat


@register_model("anthropic-chat-new")
class NewAnthropicChat(AnthropicChat):
    def _create_payload(self, *args, **kwargs):
        payload = super()._create_payload(*args, **kwargs)
        for name in ("temperature", "top_p", "top_k"):
            payload.pop(name, None)
        return payload

    def parse_generations(self, outputs, **kwargs):
        outputs = outputs if isinstance(outputs, list) else [outputs]
        return [
            "".join(block["text"] for block in out["content"] if block["type"] == "text")
            for out in outputs
        ]


if __name__ == "__main__":
    cli_evaluate()
```

```bash
python claude_eval.py --model anthropic-chat-new \
  --model_args model=claude-sonnet-5-6,num_concurrent=5,max_gen_toks=4096 \
  --gen_kwargs max_gen_toks=4096 \
  --tasks gsm8k \
  --apply_chat_template \
  --limit 20
```

The script registers the model type and then runs the normal command line.

Thinking tokens count toward the output limit, so keep `max_gen_toks` well above the length of the visible answer.

Model status: https://platform.claude.com/docs/en/about-claude/model-deprecations

## Configuration Options

Pass these in `--model_args`:

- `model`: Model identifier (required)
- `base_url`: **Full endpoint URL**, for example `http://localhost:8000/v1/completions`. The harness posts to it as given, so `.../v1` alone fails.
- `num_concurrent`: Concurrent requests (default: 1)
- `max_retries`: Attempts per request (default: 3)
- `timeout`: Request timeout in seconds (default: 300)
- `max_gen_toks`: Output token limit when the task does not set one (default: 256)
- `max_length`: Input plus output length for completions endpoints (default: 2048)
- `tokenizer`: Hugging Face tokenizer name, when it differs from `model`
- `tokenizer_backend`: `huggingface`, `tiktoken`, `remote` or `None`. Logprob tasks need a tokenizer; generation tasks do not.

`--batch_size auto` is not supported for API models and becomes 1.

## Local OpenAI-Compatible APIs

Bind local servers to `127.0.0.1`. They have no authentication by default, so `0.0.0.0` gives everyone on the network access to the model.

`local-completions` and `local-chat-completions` send `OPENAI_API_KEY` as a bearer token to whatever `base_url` you set. Unset it, or set it to the local server's own key, before you point them at another server.

### vLLM Local Server

```bash
vllm serve meta-llama/Llama-3.1-8B --host 127.0.0.1 --port 8000
```

```bash
lm_eval --model local-completions \
  --model_args model=meta-llama/Llama-3.1-8B,base_url=http://127.0.0.1:8000/v1/completions,num_concurrent=4 \
  --tasks mmlu,gsm8k
```

### llama.cpp Server

The binary is `llama-server`. Its default port changed to 9931, so set the port explicitly:

```bash
llama-server -m models/model.gguf --host 127.0.0.1 --port 8080
```

```bash
lm_eval --model local-chat-completions \
  --model_args model=local,base_url=http://127.0.0.1:8080/v1/chat/completions \
  --tasks gsm8k \
  --apply_chat_template
```

### Ollama

`ollama serve` runs in the foreground, so use a second terminal for the other commands. Ollama's completions endpoint has no `echo` or `logprobs`, so use generation tasks only:

```bash
ollama pull llama3.1:8b
lm_eval --model local-chat-completions \
  --model_args model=llama3.1:8b,base_url=http://127.0.0.1:11434/v1/chat/completions \
  --tasks gsm8k \
  --apply_chat_template
```

### Text Generation Inference (TGI)

TGI is in maintenance mode, and its maintainers recommend vLLM, SGLang or llama.cpp instead. If you already run it, publish the port on localhost only (`-p 127.0.0.1:8080:80`) and use `local-chat-completions` with `/v1/chat/completions`.

## Custom API Implementation

If the API follows the OpenAI format, use `local-chat-completions` with your `base_url`. Otherwise subclass the closest existing class and register it:

```python
# my_api.py
import os
from functools import cached_property

from lm_eval.__main__ import cli_evaluate
from lm_eval.api.registry import register_model
from lm_eval.models.openai_completions import LocalChatCompletion


@register_model("my-api")
class MyAPI(LocalChatCompletion):
    """Chat API whose answer is in `output` instead of `choices`."""

    @cached_property
    def api_key(self):
        return os.environ["MY_API_KEY"]

    def _create_payload(self, messages, generate=True, gen_kwargs=None, **kwargs):
        gen_kwargs = gen_kwargs or {}
        return {
            "model": self.model,
            "messages": messages,
            "max_tokens": gen_kwargs.get("max_gen_toks", self._max_gen_toks),
        }

    def parse_generations(self, outputs, **kwargs):
        outputs = outputs if isinstance(outputs, list) else [outputs]
        return [out["output"] for out in outputs]


if __name__ == "__main__":
    cli_evaluate()
```

```bash
python my_api.py --model my-api \
  --model_args model=my-model,base_url=https://api.example.com/v1/chat \
  --tasks gsm8k \
  --apply_chat_template \
  --limit 10
```

`outputs` is the parsed JSON body, not a response object. For logprob tasks, subclass `TemplateAPI` and implement `parse_logprobs` too.

## Comparing API and Open Models

Run the same generation tasks with the same settings on both sides:

```bash
lm_eval --model openai-chat-completions \
  --model_args model=gpt-5.4-mini,num_concurrent=5 \
  --tasks gsm8k,ifeval \
  --apply_chat_template \
  --output_path results/

lm_eval --model hf \
  --model_args pretrained=meta-llama/Llama-3.1-8B-Instruct,dtype=bfloat16 \
  --tasks gsm8k,ifeval \
  --apply_chat_template \
  --output_path results/
```

`ifeval` needs `pip install "lm-eval[ifeval]"`. Do not compare a `mmlu` score (logprobs) with a `mmlu_generative` score (generated text): they measure different things.

## Best Practices

### Cost

API providers charge per token. Run with `--limit 20 --log_samples`, read the samples, multiply the token use by the full task size, and check current prices before the full run:
- https://developers.openai.com/api/docs/pricing
- https://platform.claude.com/docs/en/about-claude/pricing

### Rate Limiting

Lower `num_concurrent` and raise `max_retries`:

```bash
lm_eval --model openai-chat-completions \
  --model_args model=gpt-5.4-mini,num_concurrent=2,max_retries=8,timeout=600 \
  --tasks gsm8k \
  --apply_chat_template
```

### Reproducibility

The harness sends `temperature=0` where the model accepts it. That reduces variation but does not make hosted models deterministic. The OpenAI and local model types also send a `seed`. The Anthropic API has no `seed` parameter, so do not add one to `--gen_kwargs`. Record the model id, date and harness version with each score.

### Caching

Responses are not cached by default. Pass a path to reuse them:

```bash
lm_eval --model openai-chat-completions \
  --model_args model=gpt-5.4-mini \
  --tasks gsm8k \
  --apply_chat_template \
  --use_cache cache/gpt-5.4-mini
```

`--cache_requests true` caches only the built prompts, not the answers.

## Troubleshooting

### "Authentication failed"

Check that the variable is set without printing it:

```bash
[ -n "$OPENAI_API_KEY" ] && echo set || echo missing
[ -n "$ANTHROPIC_API_KEY" ] && echo set || echo missing
```

### "Loglikelihood is not supported for chat completions"

The task is multiple choice. Use a `generate_until` task or a completions endpoint with logprobs.

### 404 from a local server

Check that `base_url` is the full endpoint, and that the model name matches:

```bash
curl http://127.0.0.1:8000/v1/models
```

### Anthropic rejects `stop_sequences`

The API does not accept a stop sequence that is only whitespace, and `anthropic-chat` drops those. If a task's `until` list has nothing else, lm-eval 0.4.13 sends `[null]`. Add a visible stop string, for example `--gen_kwargs until="['Question:']"`.

### Tokenizer errors with `local-completions`

`model` is also used as the Hugging Face tokenizer name. Add `tokenizer=<hf-repo>`, or `tokenizer_backend=None` for generation-only tasks.

### Self-signed certificates

Prefer `ca_cert_path=/path/to/ca.pem`. `verify_certificate=False` turns off TLS checks; use it only against a server on your own machine.

## References

- API guide: https://github.com/EleutherAI/lm-evaluation-harness/blob/main/docs/API_guide.md
- `TemplateAPI`: `lm_eval/models/api_models.py`
- OpenAI models: `lm_eval/models/openai_completions.py`
- Anthropic models: `lm_eval/models/anthropic_llms.py`
