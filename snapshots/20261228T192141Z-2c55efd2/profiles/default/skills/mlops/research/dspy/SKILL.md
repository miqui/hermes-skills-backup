---
name: dspy
description: "DSPy: declarative LM programs, auto-optimize prompts, RAG."
version: 2.0.0
author: Orchestra Research
license: MIT
dependencies: [dspy]
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [Prompt Engineering, DSPy, Declarative Programming, RAG, Agents, Prompt Optimization, LM Programming, Stanford NLP, Automatic Optimization, Modular AI]

---

# DSPy: Declarative Language Model Programming

Checked against **DSPy 3.5.1** (Python 3.10 to 3.15) on **2026-12-26**. Code blocks were run offline with DSPy's `DummyLM`, never a real model; commented-out lines were not run.

## When to Use This Skill

- Programming LM calls with typed signatures instead of hand-written prompts
- Composing multi-step pipelines, RAG, classifiers and tool-using agents
- Optimizing instructions, demonstrations or weights against a metric

## Installation

```bash
pip install dspy

# Optional extras (quote them in zsh)
pip install "dspy[openai]"      # OpenAI SDK, needed for hosted embeddings
pip install "dspy[numpy]"       # needed for dspy.retrievers.Embeddings
pip install "dspy[optuna]"      # needed for MIPROv2
pip install "dspy[litellm]"     # compatibility engine for other providers
pip install "dspy[deno]"        # managed Deno runtime for dspy.RLM
```

## Quick Start

All LMs are `dspy.LM("provider/model")`. Replace `provider/model-name` with a current model from your provider's model list.

```python
import dspy

lm = dspy.LM("provider/model-name")  # key comes from the provider env var, or api_key=
dspy.configure(lm=lm)

class QA(dspy.Signature):
    """Answer questions with short factual answers."""
    question: str = dspy.InputField()
    answer: str = dspy.OutputField(desc="often between 1 and 5 words")

qa = dspy.Predict(QA)
print(qa(question="What is the capital of France?").answer)

cot = dspy.ChainOfThought("question -> answer")
result = cot(question="John has 5 apples and gives 2 to Mary. How many are left?")
print(result.reasoning)  # dspy.Reasoning, or None with native reasoning
print(result.answer)
```

## LM Configuration

| Service | Model string | Credentials |
|---|---|---|
| OpenAI | `openai/<model>` | `OPENAI_API_KEY` |
| Anthropic | `anthropic/<model>` | `ANTHROPIC_API_KEY` |
| Google AI Studio | `gemini/<model>` | `GEMINI_API_KEY` |
| Local Ollama | `ollama_chat/<model>` | none; Ollama must be running |

For an OpenAI-compatible server, set the base URL and pin the Chat API:

```python
import dspy

lm = dspy.LM(
    "openai/your-model-name",
    api_base="http://localhost:8000/v1",
    api_key="EMPTY",
    model_type="chat",
)
```

Use `dspy.context` for a temporary or per-thread override:

```python
import dspy

cheap_lm = dspy.LM("provider/small-model-name")
strong_lm = dspy.LM("provider/large-model-name")
dspy.configure(lm=cheap_lm)

program = dspy.ChainOfThought("question -> answer")

with dspy.context(lm=strong_lm):
    result = program(question="Why is the sky blue?")
```

## Signatures and Modules

Signatures are inline strings (`"context, question -> answer"`, `"text -> score: float"`) or `dspy.Signature` classes. Type annotations, including Pydantic models and `Literal`, are honoured by `dspy.Predict` itself.

| Module | Use |
|---|---|
| `dspy.Predict` | one call, no reasoning field |
| `dspy.ChainOfThought` | adds a `reasoning` output |
| `dspy.ReAct` | tool-using agent loop |
| `dspy.RLM` | model writes and runs Python in a sandbox |
| `dspy.MultiChainComparison` | compare several reasoning attempts |
| `dspy.Refine`, `dspy.BestOfN` | retry against a reward function |

Details: `references/modules.md`.

## Optimize and Evaluate

```python
import dspy
from dspy.evaluate import Evaluate
from dspy.teleprompt import BootstrapFewShot

dspy.configure(lm=dspy.LM("provider/model-name"))

trainset = [
    dspy.Example(question="What is 2+2?", answer="4").with_inputs("question"),
    dspy.Example(question="What is 3+5?", answer="8").with_inputs("question"),
]
devset = [dspy.Example(question="What is 6+1?", answer="7").with_inputs("question")]

def exact_match(example, pred, trace=None):
    return example.answer == pred.answer

program = dspy.ChainOfThought("question -> answer")
evaluate = Evaluate(devset=devset, metric=exact_match, num_threads=4)
before = evaluate(program)

optimizer = BootstrapFewShot(metric=exact_match, max_bootstrapped_demos=3)
optimized = optimizer.compile(program, trainset=trainset)
after = evaluate(optimized)

# Evaluate returns an EvaluationResult; .score is on a 0-100 scale
print(f"Change: {after.score - before.score:.2f} points")

optimized.save("qa_v1.json")
loaded = dspy.ChainOfThought("question -> answer")
loaded.load("qa_v1.json")
```

Other optimizers (MIPROv2, GEPA, KNNFewShot, BootstrapFinetune): `references/optimizers.md`.

## Rules and Pitfalls

- **Never pass model-supplied text to `eval()` or `exec()`.** Tool arguments are chosen by the model, so prompt injection reaches them, and emptying `__builtins__` is not a sandbox. Use the AST calculator in `references/modules.md`.
- **Default adapter is `dspy.XMLAdapter`** with native function calling. For the old field-delimiter prompts, set `dspy.configure(adapter=dspy.ChatAdapter())`.
- **`Module.history` is DSPy's LM call log.** Do not use `self.history` for chat turns.
- **Caching is on by default** (memory and disk). Repeating an identical call returns the cached answer, so loops do not sample new ones. Use `n=` with `dspy.majority`, or `dspy.BestOfN`.
- **Sensitive data:** use `dspy.configure_cache(enable_disk_cache=False)`, and keep per-user conversation state outside shared module instances.
- **Saved programs:** prefer `.json`. Loading pickle (`allow_pickle=True`) can run arbitrary code; do it only for files you trust.
- **Upgrading from 3.4 or earlier:** `ProgramOfThought`, `CodeAct`, `TypedPredictor` and the provider-specific LM classes are not available; `ReAct` returns `history` instead of `trajectory`. Recompile and re-evaluate optimized programs.

Inspect the last LM call after running a module:

```python
import dspy

dspy.inspect_history(n=1)
```

## Resources

- Documentation: https://dspy.ai
- Upgrade guide: https://dspy.ai/current/community/upgrading-to-3-5/
- GitHub: https://github.com/stanfordnlp/dspy

## See Also

- `references/modules.md` - modules, tools, composition
- `references/optimizers.md` - optimizers and metrics
- `references/examples.md` - RAG, agents, classification, extraction, chat
