# Server Deployment Guide

Production deployment of llama.cpp server with OpenAI-compatible API.

## Direct from Hugging Face Hub

Prefer the model repo's local-app page first:

```text
https://huggingface.co/<repo>?local-app=llama.cpp
```

If the page shows an exact snippet, copy it. If not, use one of these forms:

```bash
# Choose a quant label directly from the Hub repo
llama-server -hf bartowski/Llama-3.2-3B-Instruct-GGUF:Q8_0 --port 8080
```

```bash
# Pin an exact GGUF file from the repo tree
llama-server \
    --hf-repo microsoft/Phi-3-mini-4k-instruct-gguf \
    --hf-file Phi-3-mini-4k-instruct-q4.gguf \
    --port 8080 \
    -c 4096
```

Use the file-specific form when the repo has custom naming or when you already extracted the exact filename from the tree API.

## Server Modes

### llama-server

```bash
# Basic server, reachable from this machine only (127.0.0.1 is the default host)
./llama-server \
    -m models/llama-2-7b-chat.Q4_K_M.gguf \
    --port 8080 \
    -c 4096  # Context size

# With GPU acceleration
./llama-server \
    -m models/llama-2-70b.Q4_K_M.gguf \
    --port 8080 \
    -ngl 40  # Offload 40 layers to GPU
```

Pass `--port` explicitly: the default is now 9931, not 8080.

### Exposing the server

There is no authentication by default. Before using a `--host` other than `127.0.0.1`:

- Set a key with `--api-key-file keys.txt` (one key per line) or the `LLAMA_API_KEY` environment variable. A key passed as `--api-key` is visible in the process list. Clients send `Authorization: Bearer <key>`.
- `/health` stays public even with a key.
- Put TLS in front of the server and restrict access with a firewall.
- Do not enable `--tools`, `--agent` or `--ui-mcp-proxy` on a server that others can reach. The llama.cpp docs say not to use them in untrusted environments.

## OpenAI-Compatible API

### Chat completions
```bash
curl http://localhost:8080/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "llama-2",
    "messages": [
      {"role": "system", "content": "You are helpful"},
      {"role": "user", "content": "Hello"}
    ],
    "temperature": 0.7,
    "max_tokens": 100
  }'
```

### Streaming
```bash
curl http://localhost:8080/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "llama-2",
    "messages": [{"role": "user", "content": "Count to 10"}],
    "stream": true
  }'
```

## Docker Deployment

Use the official images. `--host 0.0.0.0` is needed inside the container; publishing on `127.0.0.1` keeps the port off the network.

```bash
# CUDA (needs the NVIDIA container toolkit)
docker run --rm --gpus all \
    -v "$PWD/models:/models:ro" \
    -p 127.0.0.1:8080:8080 \
    ghcr.io/ggml-org/llama.cpp:server-cuda-v1.2.0 \
    -m /models/model.gguf --host 0.0.0.0 --port 8080 -ngl 99

# CPU only
docker run --rm \
    -v "$PWD/models:/models:ro" \
    -p 127.0.0.1:8080:8080 \
    ghcr.io/ggml-org/llama.cpp:server-v1.2.0 \
    -m /models/model.gguf --host 0.0.0.0 --port 8080
```

There are also `server-rocm`, `server-vulkan` and `server-intel` images.

## Monitoring

```bash
# Prometheus metrics (start the server with --metrics; off by default)
curl http://localhost:8080/metrics

# Health check
curl http://localhost:8080/health
```

**Metrics**:
- `llamacpp:prompt_tokens_total`
- `llamacpp:tokens_predicted_total`
- `llamacpp:prompt_tokens_seconds` (average prompt throughput)
- `llamacpp:predicted_tokens_seconds` (average generation throughput)
- `llamacpp:requests_processing`
- `llamacpp:requests_deferred`

## Load Balancing

**NGINX**:
```nginx
upstream llama_cpp {
    server llama1:8080;
    server llama2:8080;
}

server {
    listen 127.0.0.1:8000;  # add TLS and access control before listening on a public address

    location / {
        proxy_pass http://llama_cpp;
        proxy_read_timeout 300s;
        proxy_buffering off;  # pass streamed tokens through immediately
    }
}
```

## Performance Tuning

**Parallel requests**:
```bash
./llama-server \
    -m model.gguf \
    -np 4  # 4 parallel slots (default: chosen automatically)
```

**Continuous batching** (on by default; `--no-cont-batching` turns it off):
```bash
./llama-server \
    -m model.gguf \
    --cont-batching
```

**Prompt caching** (on by default; `--no-cache-prompt` turns it off):
```bash
./llama-server \
    -m model.gguf \
    --cache-prompt
```
