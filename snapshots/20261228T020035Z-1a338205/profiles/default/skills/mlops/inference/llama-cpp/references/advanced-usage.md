# GGUF Advanced Usage Guide

## Speculative Decoding

### Draft Model Approach

```bash
# Use a smaller model with the same vocabulary as the draft
./llama-server \
    -m large-model-q4_k_m.gguf \
    -md draft-model-q4_k_m.gguf \
    --spec-type draft-simple \
    --spec-draft-n-max 8 \
    --port 8080
```

`--draft`, `--draft-max` and `--draft-min` were removed; use `--spec-draft-n-max` and `--spec-draft-n-min`.

### Self-Speculative Decoding

```bash
# No draft model: reuse n-grams already seen in the context.
# Works best when the output repeats the input, such as code edits.
./llama-server -m model-q4_k_m.gguf \
    --spec-type ngram-simple \
    --port 8080
```

## Batched Inference

### Process Multiple Prompts

```python
from llama_cpp import Llama

llm = Llama(
    model_path="model-q4_k_m.gguf",
    n_ctx=4096,
    n_gpu_layers=35,
    n_batch=512
)

prompts = [
    "What is Python?",
    "Explain machine learning.",
    "Describe neural networks."
]

# Prompts run one after another. For concurrent requests, use the server below.
for prompt in prompts:
    output = llm(prompt, max_tokens=100)
    print(f"Q: {prompt}")
    print(f"A: {output['choices'][0]['text']}\n")
```

### Server Batching

```bash
# 4 concurrent slots; continuous batching is on by default
./llama-server -m model-q4_k_m.gguf \
    --port 8080 \
    -ngl 35 \
    -c 4096 \
    --parallel 4
```

## Custom Model Conversion

### Convert with Vocabulary Modifications

```python
# custom_convert.py
import subprocess
import sys

from transformers import AutoModelForCausalLM, AutoTokenizer

def convert_with_custom_vocab(model_path, work_path, output_path):
    """Add a token, save a modified copy to work_path, convert that copy."""
    tokenizer = AutoTokenizer.from_pretrained(model_path)
    model = AutoModelForCausalLM.from_pretrained(model_path, dtype="auto")

    tokenizer.add_tokens(["<|custom|>"], special_tokens=True)
    # Grow the embeddings only if needed; never shrink a padded matrix
    if len(tokenizer) > model.get_input_embeddings().weight.shape[0]:
        model.resize_token_embeddings(len(tokenizer))

    tokenizer.save_pretrained(work_path)
    model.save_pretrained(work_path)

    subprocess.run(
        [sys.executable, "llama.cpp/convert_hf_to_gguf.py", work_path,
         "--outfile", output_path],
        check=True,
    )

# The new token is untrained: fine-tune the model before relying on it.
```

### Convert Specific Architecture

```bash
# For Mistral-style models
python convert_hf_to_gguf.py ./mistral-model \
    --outfile mistral-f16.gguf \
    --outtype f16

# For Qwen models
python convert_hf_to_gguf.py ./qwen-model \
    --outfile qwen-f16.gguf \
    --outtype f16

# For Phi models
python convert_hf_to_gguf.py ./phi-model \
    --outfile phi-f16.gguf \
    --outtype f16
```

## Advanced Quantization

### Mixed Quantization

```bash
# Options go before the file names. Keep the output layer unquantized:
./llama-quantize --leave-output-tensor \
    model-f16.gguf model-mixed.gguf Q4_K_M
```

### Quantization with Token Embeddings

```bash
# Keep embeddings at higher precision
./llama-quantize --token-embedding-type f16 \
    model-f16.gguf model-q4.gguf Q4_K_M
```

### IQ Quantization (Importance-aware)

```bash
# Ultra-low bit quantization with importance
./llama-quantize --imatrix imatrix.gguf \
    model-f16.gguf model-iq2_xxs.gguf IQ2_XXS

# Available IQ types: IQ2_XXS, IQ2_XS, IQ2_S, IQ3_XXS, IQ3_XS, IQ3_S, IQ4_XS
```

## Memory Optimization

### Memory Mapping

```python
from llama_cpp import Llama

# Use memory mapping for large models
llm = Llama(
    model_path="model-q4_k_m.gguf",
    use_mmap=True,       # Memory map the model
    use_mlock=False,     # Don't lock in RAM
    n_gpu_layers=35
)
```

### Partial GPU Offload

```python
# Calculate layers to offload based on VRAM
import subprocess

def get_free_vram_gb():
    result = subprocess.run(
        ['nvidia-smi', '--query-gpu=memory.free', '--format=csv,nounits,noheader'],
        capture_output=True, text=True
    )
    return int(result.stdout.strip()) / 1024

# Estimate layers based on VRAM (rough: 0.5GB per layer for 7B Q4)
free_vram = get_free_vram_gb()
layers_to_offload = int(free_vram / 0.5)

llm = Llama(
    model_path="model-q4_k_m.gguf",
    n_gpu_layers=min(layers_to_offload, 35)  # Cap at total layers
)
```

### KV Cache Optimization

```python
from llama_cpp import Llama

# Optimize KV cache for long contexts
llm = Llama(
    model_path="model-q4_k_m.gguf",
    n_ctx=8192,          # Large context
    n_gpu_layers=35,
    flash_attn=True,     # needed to quantize the V cache
    type_k=8,            # GGML_TYPE_Q8_0
    type_v=8,            # GGML_TYPE_Q8_0
    # Or use 2 (GGML_TYPE_Q4_0) for more compression. 1 is F16, the default.
)
```

## Context Management

### Context Shifting

```python
from llama_cpp import Llama

llm = Llama(
    model_path="model-q4_k_m.gguf",
    n_ctx=4096,
    n_gpu_layers=35
)

# Handle long conversations with context shifting
conversation = []
max_history = 10

def chat(user_message):
    global conversation
    conversation.append({"role": "user", "content": user_message})

    # Keep only recent history
    if len(conversation) > max_history * 2:
        conversation = conversation[-max_history * 2:]

    response = llm.create_chat_completion(
        messages=conversation,
        max_tokens=256
    )

    assistant_message = response["choices"][0]["message"]["content"]
    conversation.append({"role": "assistant", "content": assistant_message})
    return assistant_message
```

### Save and Load State

```bash
# Save the evaluated prompt to a file, so a long prefix is processed once
./llama-completion -m model.gguf -no-cnv \
    --prompt-cache prompt.cache \
    -f long-prefix.txt \
    -n 100

# Reuse it: the new prompt must start with the same text
./llama-completion -m model.gguf -no-cnv \
    --prompt-cache prompt.cache --prompt-cache-ro \
    -f long-prefix-plus-question.txt \
    -n 100
```

## Grammar Constrained Generation

### JSON Output

```python
from llama_cpp import Llama, LlamaGrammar

# Define JSON grammar
json_grammar = LlamaGrammar.from_string('''
root ::= object
object ::= "{" ws pair ("," ws pair)* "}" ws
pair ::= string ":" ws value
value ::= string | number | object | array | "true" | "false" | "null"
array ::= "[" ws value ("," ws value)* "]" ws
string ::= "\\"" [^"\\\\]* "\\""
number ::= [0-9]+
ws ::= [ \\t\\n]*
''')

llm = Llama(model_path="model-q4_k_m.gguf", n_gpu_layers=35)

output = llm(
    "Output a JSON object with name and age:",
    grammar=json_grammar,
    max_tokens=100
)
print(output["choices"][0]["text"])
```

### Custom Grammar

```python
# Grammar for specific format
answer_grammar = LlamaGrammar.from_string('''
root ::= "Answer: " letter "\\n" "Explanation: " explanation
letter ::= [A-D]
explanation ::= [a-zA-Z0-9 .,!?]+
''')

output = llm(
    "Q: What is 2+2? A) 3 B) 4 C) 5 D) 6",
    grammar=answer_grammar,
    max_tokens=100
)
```

## LoRA Integration

### Load LoRA Adapter

```bash
# Apply LoRA at runtime
./llama-cli -m base-model-q4_k_m.gguf \
    --lora lora-adapter.gguf \
    -p "Hello!"
```

### Multiple LoRA Adapters

```bash
# Stack multiple adapters
./llama-cli -m base-model.gguf \
    --lora-scaled adapter1.gguf:0.5,adapter2.gguf:0.5 \
    -p "Hello!"
```

### Python LoRA Usage

```python
from llama_cpp import Llama

llm = Llama(
    model_path="base-model-q4_k_m.gguf",
    lora_path="lora-adapter.gguf",
    lora_scale=1.0,
    n_gpu_layers=35
)
```

## Embedding Generation

### Extract Embeddings

```python
import llama_cpp
from llama_cpp import Llama

llm = Llama(
    model_path="embedding-model.gguf",
    embedding=True,      # Enable embedding mode
    pooling_type=llama_cpp.LLAMA_POOLING_TYPE_MEAN,  # One vector per text; use the type the model expects
    n_gpu_layers=35
)

# Get embeddings
embeddings = llm.embed("This is a test sentence.")
print(f"Embedding dimension: {len(embeddings)}")
```

### Batch Embeddings

```python
texts = [
    "Machine learning is fascinating.",
    "Deep learning uses neural networks.",
    "Python is a programming language."
]

embeddings = [llm.embed(text) for text in texts]

# Calculate similarity
import numpy as np

def cosine_similarity(a, b):
    return np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))

sim = cosine_similarity(embeddings[0], embeddings[1])
print(f"Similarity: {sim:.4f}")
```

## Performance Tuning

### Benchmark Script

```python
import time
from llama_cpp import Llama

def benchmark(model_path, prompt, n_tokens=100, n_runs=5):
    llm = Llama(
        model_path=model_path,
        n_gpu_layers=35,
        n_ctx=2048,
        verbose=False
    )

    # Warmup
    llm(prompt, max_tokens=10)

    # Benchmark
    times = []
    for _ in range(n_runs):
        start = time.time()
        output = llm(prompt, max_tokens=n_tokens)
        elapsed = time.time() - start
        # Generation can stop early, so count the tokens actually produced
        times.append((elapsed, output["usage"]["completion_tokens"]))

    avg_time = sum(t for t, _ in times) / len(times)
    tokens_per_sec = sum(n for _, n in times) / sum(t for t, _ in times)

    print(f"Model: {model_path}")
    print(f"Avg time: {avg_time:.2f}s")
    print(f"Tokens/sec: {tokens_per_sec:.1f}")

    return tokens_per_sec

# Compare quantizations
for quant in ["q4_k_m", "q5_k_m", "q8_0"]:
    benchmark(f"model-{quant}.gguf", "Explain quantum computing:", 100)
```

### Optimal Configuration Finder

```python
def find_optimal_config(model_path):
    """Find the fastest n_gpu_layers and n_batch that load on this machine."""
    from llama_cpp import Llama
    import gc
    import time

    best_config = None
    best_speed = 0

    for n_gpu_layers in range(0, 50, 5):
        for n_batch in [128, 256, 512, 1024]:
            try:
                gc.collect()
                llm = Llama(
                    model_path=model_path,
                    n_gpu_layers=n_gpu_layers,
                    n_batch=n_batch,
                    n_ctx=2048,
                    verbose=False
                )

                # Quick benchmark
                start = time.time()
                out = llm("Hello", max_tokens=50)
                speed = out["usage"]["completion_tokens"] / (time.time() - start)

                if speed > best_speed:
                    best_speed = speed
                    best_config = {
                        "n_gpu_layers": n_gpu_layers,
                        "n_batch": n_batch,
                        "speed": speed
                    }

                del llm
                gc.collect()

            except Exception as e:
                print(f"Failed at layers={n_gpu_layers}, batch={n_batch}: {e}")
                break

    return best_config
```

## Multi-GPU Setup

### Distribute Across GPUs

```bash
# Split model across multiple GPUs
./llama-cli -m large-model.gguf \
    --tensor-split 0.5,0.5 \
    -ngl 60 \
    -p "Hello!"
```

### Python Multi-GPU

```python
import os
os.environ["CUDA_VISIBLE_DEVICES"] = "0,1"

from llama_cpp import Llama

llm = Llama(
    model_path="large-model-q4_k_m.gguf",
    n_gpu_layers=60,
    tensor_split=[0.5, 0.5]  # Split evenly across 2 GPUs
)
```

## Custom Builds

The Makefile build was removed; use CMake. Binaries land in `build/bin/`. Use a separate build directory per configuration.

```bash
# CPU with OpenBLAS (speeds up prompt processing)
cmake -B build-blas -DGGML_BLAS=ON -DGGML_BLAS_VENDOR=OpenBLAS
cmake --build build-blas --config Release -j 8

# CUDA
cmake -B build-cuda -DGGML_CUDA=ON
cmake --build build-cuda --config Release -j 8

# CUDA for specific GPU architectures only
cmake -B build-cuda86 -DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES="86"
cmake --build build-cuda86 --config Release -j 8
```
