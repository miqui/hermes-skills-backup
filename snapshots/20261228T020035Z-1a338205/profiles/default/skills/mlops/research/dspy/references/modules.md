# DSPy Modules

Checked against DSPy 3.5.1 on 2026-12-26. Configure an LM first (see `../SKILL.md`):

```python
import dspy

dspy.configure(lm=dspy.LM("provider/model-name"))  # pick a current model
```

## Custom Module

```python
import dspy

class Pipeline(dspy.Module):
    def __init__(self):
        super().__init__()
        self.outline = dspy.Predict("topic -> outline")
        self.write = dspy.ChainOfThought("outline -> draft")

    def forward(self, topic):
        outline = self.outline(topic=topic).outline
        return self.write(outline=outline)

result = Pipeline()(topic="structured generation")  # call the module, not .forward()
print(result.draft)
```

Do not assign your own `self.history`: DSPy appends LM call records to `Module.history`.

## ChainOfThought

`dspy.ChainOfThought(signature, rationale_field=None, rationale_field_type=None, **config)` prepends a `reasoning` output.

- The default type is `dspy.Reasoning`. With native model reasoning the value may be `None`.
- Pass `rationale_field_type=str` to always request a short text plan.
- A custom field takes a description: `rationale_field=dspy.OutputField(desc="...")`.

```python
import dspy

cot = dspy.ChainOfThought("question -> answer", rationale_field_type=str)
result = cot(question="If I have 5 apples and give away 2, how many remain?")
print(result.reasoning)
print(result.answer)
```

## ReAct (tool-using agent)

`dspy.ReAct(signature, tools, max_iters=20)`. Tools are plain functions with type hints and a docstring, or `dspy.Tool` objects. The model chooses the arguments, so treat every argument as untrusted input.

**Never call `eval()` or `exec()` on a tool argument**, even with `__builtins__` emptied. For arithmetic, walk the syntax tree and allow only listed node types:

```python
import ast
import operator

import dspy

_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

def calculate(expression: str) -> float:
    """Evaluate arithmetic with + - * / and parentheses."""
    if len(expression) > 200:
        raise ValueError("expression too long")

    def walk(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](walk(node.left), walk(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](walk(node.operand))
        raise ValueError("unsupported expression")

    return walk(ast.parse(expression, mode="eval").body)

agent = dspy.ReAct("question -> answer", tools=[calculate], max_iters=5)
result = agent(question="What is 15 percent of 240?")
print(result.answer)
print(result.termination_reason)  # "submit" or "forced_submit"
print(result.history.messages)    # one event per turn
```

- The agent finishes by calling an internal `submit` tool.
- Reserved: inputs `history`, `tools`, `turn_budget`; outputs `history`, `termination_reason`; tool name `submit`.
- Tool exceptions are returned to the model as error results.
- Pass `history=result.history` to continue a conversation.
- There is no automatic history truncation.

## RLM (code-executing reasoning)

`dspy.RLM` has the model write Python and run it. By default it runs in a Deno/Pyodide sandbox, which needs Deno 2.x (`pip install "dspy[deno]"`). Do not swap in `dspy.LocalInterpreter` for untrusted input: its own documentation says it is not a security sandbox and keeps your files, environment and network access.

```python
import dspy

rlm = dspy.RLM("numbers, question -> answer", max_iters=10, max_llm_calls=10)
# rlm(numbers=[3, 1, 2], question="What is the median?")
```

## MultiChainComparison

It compares `M` attempts that you generate first. The default is `M=3`, and the count must match.

```python
import dspy

question = "What is 17 * 3?"
attempts = dspy.ChainOfThought("question -> answer", n=3, rationale_field_type=str)
compare = dspy.MultiChainComparison("question -> answer", M=3)

completions = attempts(question=question).completions
print(compare(completions, question=question).answer)
```

It sets `temperature=0.7` unless you pass another value; check that your model accepts it.

## Majority voting

Ask for several candidates in one module call. A loop of identical calls hits the cache and returns the same answer.

```python
import dspy

predictor = dspy.Predict("question -> answer", n=5)
print(dspy.majority(predictor(question="What is 2+2?")).answer)
```

`n` candidates are requested one at a time, so cost scales with `n`.

## Refine and BestOfN (retry against a reward)

Both run the module up to `N` times with `temperature=1.0` and distinct rollout IDs, stop at `threshold`, and otherwise return the best attempt. `Refine` also makes an LM call to turn a failed attempt into a hint. A result below `threshold` can still be returned, so validate it.

```python
import dspy

def is_number(args, pred) -> float:
    try:
        float(pred.solution)
        return 1.0
    except (TypeError, ValueError):
        return 0.0

base = dspy.ChainOfThought("problem -> solution")
solve = dspy.Refine(base, N=3, reward_fn=is_number, threshold=1.0)
sample = dspy.BestOfN(base, N=3, reward_fn=is_number, threshold=1.0)

print(solve(problem="What is 15% of 80?").solution)
print(sample(problem="What is 15% of 80?").solution)
```

## Batch and Persistence

```python
import dspy

program = dspy.ChainOfThought("question -> answer")
results = program.batch(
    [dspy.Example(question=q).with_inputs("question") for q in ["2+2?", "3+3?"]],
    num_threads=2,
)

program.save("program.json")                  # state: demos, instructions
fresh = dspy.ChainOfThought("question -> answer")
fresh.load("program.json")
```

`save(directory, save_program=True)` pickles the whole program; restoring it needs `dspy.load(directory, allow_pickle=True)`, which can run arbitrary code. Only load files you trust.

## Selection Guide

| Task | Module |
|---|---|
| Classification, extraction | `Predict` with typed outputs |
| Multi-step reasoning | `ChainOfThought` |
| Tools, lookups, arithmetic | `ReAct` |
| Computation over large or complex data | `RLM` |
| Output must pass a check | `Refine` / `BestOfN` |
| Ambiguous questions | `majority` or `MultiChainComparison` |

Track token usage with `dspy.configure(track_usage=True)` and `prediction.get_lm_usage()`.
