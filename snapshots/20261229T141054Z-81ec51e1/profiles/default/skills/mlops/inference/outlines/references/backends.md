# Backends

Checked against Outlines 1.3.3 on 2026-12-26. Outlines wraps an object you create with the inference library, and passes inference arguments through to it. Replace `org/model-name` and file paths with a current model you trust.

| Backend | Loader | Constraint applied by | Token limit argument |
|---|---|---|---|
| transformers | `from_transformers` | Outlines, in-process | `max_new_tokens` |
| llama.cpp | `from_llamacpp` | Outlines, in-process | `max_tokens` |
| vLLM server | `from_vllm` | the server | `max_tokens` |
| vLLM offline | `from_vllm_offline` | vLLM | `sampling_params` |
| OpenAI | `from_openai` | the provider | `max_completion_tokens` |

## Transformers

```python
import outlines
from transformers import AutoModelForCausalLM, AutoTokenizer

MODEL = "org/model-name"
model = outlines.from_transformers(
    AutoModelForCausalLM.from_pretrained(MODEL),
    AutoTokenizer.from_pretrained(MODEL),
)
print(model("What is the capital of Latvia?", max_new_tokens=20))
```

Device placement, dtype and quantization are set on the `transformers` objects; see the Hugging Face documentation for your version. `from_transformers` also takes `device_dtype=` (a `torch.dtype`). Batch generation works with `.batch([...])`; streaming does not.

Never add `trust_remote_code=True` without reviewing the repository code and pinning the revision.

## llama.cpp

```python
import outlines
from llama_cpp import Llama

llm = Llama(
    model_path="./models/model.gguf",
    n_ctx=4096,       # default is 512
    n_gpu_layers=-1,  # all layers on GPU; default 0
)
model = outlines.from_llamacpp(llm)  # chat_mode=True by default
print(model("What is the capital of Latvia?", max_tokens=20))
```

With `chat_mode=False`, prompts are raw completions and llama.cpp's default `max_tokens` is 16. Streaming works (`model.stream`); batch generation does not.

## vLLM Server

Start the stock server, then connect with an OpenAI client:

```bash
vllm serve org/model-name
```

```python
from typing import Literal

import outlines
from openai import OpenAI

client = OpenAI(base_url="http://localhost:8000/v1", api_key="EMPTY")
model = outlines.from_vllm(client, "org/model-name")
print(model("Is water wet? Answer yes or no.", Literal["yes", "no"], max_tokens=5))
```

- **Needs vLLM server 0.12 or later.** Outlines sends the `structured_outputs` field; older servers silently ignore it and return unconstrained text.
- What is enforced depends on the server's structured-output backend, including grammar syntax. Validate every response.
- No batch method. Pass an `AsyncOpenAI` client to get an async model and send requests concurrently.
- In a container, run the official server image as it is. Its entrypoint is `vllm serve`, so do not build an application image on it with `CMD ["python", ...]`.

## vLLM Offline

Install `vllm` before `outlines`.

```python
import outlines
from pydantic import BaseModel
from vllm import LLM, SamplingParams

class Character(BaseModel):
    name: str
    age: int

model = outlines.from_vllm_offline(LLM(model="org/model-name"))
raw = model(
    "Create a character as JSON.",
    Character,
    sampling_params=SamplingParams(max_tokens=200),  # default is 16
)
character = Character.model_validate_json(raw)
```

`LLM(...)` options such as `tensor_parallel_size`, `quantization` and `revision` are documented by vLLM. `trust_remote_code` is `False` by default; leave it so.

## OpenAI

The provider enforces the schema server-side; Outlines applies no local token masking.

```python
import outlines
from openai import OpenAI
from pydantic import BaseModel

class Person(BaseModel):
    name: str
    age: int

model = outlines.from_openai(OpenAI(), "model-name")  # pick from the provider's model list
raw = model("Create a person as JSON.", Person, max_completion_tokens=200)
person = Person.model_validate_json(raw)
```

- Supported output types: Pydantic, dataclass, `TypedDict`, `JsonSchema`, and `dict` (JSON mode).
- `Literal`, `int`, `Choice`, `Regex` and `CFG` raise `TypeError`. Put a choice in a model field instead.
- No batch method.

## Grammars

`CFG` on a local model uses llguidance (`pip install "outlines[llguidance]"`) and accepts Lark-style grammars.

```python
from outlines import Generator
from outlines.types import CFG

grammar = r"""
start: sum
sum: NUMBER (("+" | "-") NUMBER)*
NUMBER: /[0-9]+/
"""

generator = Generator(model, CFG(grammar))
print(generator("Write an addition: ", max_new_tokens=30))
```
