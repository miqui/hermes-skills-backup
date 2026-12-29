# DSPy Optimizers

Checked against DSPy 3.5.1 on 2026-12-26. Optimizers live in `dspy.teleprompt`. They call your LM many times, so they cost money on hosted models.

| Optimizer | Changes | Extra requirement |
|---|---|---|
| `BootstrapFewShot` | demonstrations | none |
| `BootstrapFewShotWithRandomSearch` | demonstrations, searched over candidates | none |
| `KNNFewShot` | demonstrations chosen per input | an embedder |
| `MIPROv2` | instructions and demonstrations | `dspy[optuna]` |
| `GEPA` | instructions, from textual feedback | a reflection LM |
| `COPRO` | instructions | none |
| `BootstrapFinetune` | model weights | a provider that supports fine-tuning |

## Shared setup

Later blocks reuse these names.

```python
import dspy
from dspy.evaluate import Evaluate

dspy.configure(lm=dspy.LM("provider/model-name"))  # pick a current model

pairs = [("2+2?", "4"), ("3+5?", "8"), ("10-3?", "7"), ("6+1?", "7")]
data = [dspy.Example(question=q, answer=a).with_inputs("question") for q, a in pairs]
trainset, valset, testset = data[:2], data[2:3], data[3:]

def metric(example, pred, trace=None):
    return example.answer.strip().lower() == pred.answer.strip().lower()

program = dspy.ChainOfThought("question -> answer")
evaluate = Evaluate(devset=testset, metric=metric, num_threads=2)
```

The toy split only shows the shape of the calls. Use real, representative data, and keep the test set out of optimization.

## BootstrapFewShot

```python
from dspy.teleprompt import BootstrapFewShot, BootstrapFewShotWithRandomSearch

optimizer = BootstrapFewShot(
    metric=metric,
    max_bootstrapped_demos=4,  # default 4
    max_labeled_demos=16,      # default 16
    max_rounds=1,              # default 1
)
fewshot = optimizer.compile(program, trainset=trainset)

search = BootstrapFewShotWithRandomSearch(metric=metric, num_candidate_programs=4)
searched = search.compile(program, trainset=trainset, valset=valset)
```

## KNNFewShot

The trainset and the embedder go to the constructor; `compile` takes only the program. Hosted embedders need `dspy[numpy,openai]`.

```python
from dspy.teleprompt import KNNFewShot

knn = KNNFewShot(k=2, trainset=trainset, vectorizer=dspy.Embedder("openai/<embedding-model>"))
knn_program = knn.compile(program)
```

## MIPROv2

Use `auto="light"`, `"medium"` or `"heavy"` (default `"light"`):

```python
from dspy.teleprompt import MIPROv2

mipro = MIPROv2(metric=metric, auto="light")
tuned = mipro.compile(program, trainset=trainset, valset=valset)
```

For manual control set `auto=None` and give both `num_candidates` (constructor) and `num_trials` (`compile`). Combining `auto` with either one raises `ValueError`. In manual mode `compile` minibatches by default (`minibatch_size=35`), so pass `minibatch=False` if the validation set is smaller.

```python
from dspy.teleprompt import MIPROv2

manual = MIPROv2(metric=metric, auto=None, num_candidates=3)
manual_program = manual.compile(
    program, trainset=trainset, valset=valset, num_trials=3, minibatch=False
)
```

## GEPA

The metric must accept `(gold, pred, trace, pred_name, pred_trace)` and may return a score with feedback. Set exactly one of `auto`, `max_full_evals` or `max_metric_calls`, and give a `reflection_lm` (or an `instruction_proposer`). `dspy` installs the `gepa` package only on Python below 3.15.

```python
import dspy
from dspy.teleprompt import GEPA

def feedback_metric(gold, pred, trace=None, pred_name=None, pred_trace=None):
    ok = gold.answer == pred.answer
    feedback = "Correct." if ok else f"Expected {gold.answer}; reply with the number only."
    return dspy.Prediction(score=float(ok), feedback=feedback)

gepa = GEPA(metric=feedback_metric, max_metric_calls=20, reflection_lm=dspy.LM("provider/large-model-name"))
# gepa_program = gepa.compile(program, trainset=trainset, valset=valset)
```

## COPRO

```python
from dspy.teleprompt import COPRO

copro = COPRO(metric=metric, breadth=4, depth=2)
copro_program = copro.compile(program, trainset=trainset, eval_kwargs={"num_threads": 2})
```

## BootstrapFinetune

`compile` **starts fine-tuning jobs itself (billable)** and swaps the fine-tuned LMs into the predictors. It does not just export a file.

- Every predictor needs an LM first: `program.set_lm(lm)`.
- Constructor: `metric, multitask, train_kwargs, adapter, exclude_demos, num_threads`.
- The LM's provider must support fine-tuning, or `compile` raises an error.
- OpenAI's self-serve fine-tuning API shut down on 2026-12-15, so it cannot be used for new jobs. Confirm that your provider supports fine-tuning before planning on this optimizer.

```python
from dspy.teleprompt import BootstrapFinetune

finetuner = BootstrapFinetune(metric=metric, num_threads=4)
# program.set_lm(finetunable_lm)
# finetuned = finetuner.compile(program, trainset=trainset)  # starts a paid job
```

## Metrics

A metric takes `(example, pred, trace=None)` and returns a bool or a number. During bootstrapping `trace` is not `None`, so you can be stricter there.

```python
def f1_score(example, pred, trace=None):
    predicted = set(pred.answer.lower().split())
    gold = set(example.answer.lower().split())
    common = predicted & gold
    if not common:
        return 0.0
    precision = len(common) / len(predicted)
    recall = len(common) / len(gold)
    score = 2 * precision * recall / (precision + recall)
    return score if trace is None else score >= 0.8
```

## Compare Against a Baseline

`Evaluate` returns an `EvaluationResult`; compare `.score` (0-100).

```python
from dspy.teleprompt import BootstrapFewShot

baseline = evaluate(program).score
candidate = BootstrapFewShot(metric=metric).compile(program, trainset=trainset)
optimized = evaluate(candidate).score
print(f"{baseline:.1f} -> {optimized:.1f} ({optimized - baseline:+.1f} points)")

if optimized > baseline:
    candidate.save("best.json")
```

## Pitfalls

- Optimizing and evaluating on the same data overstates quality.
- A too-strict metric leaves bootstrapping with no accepted demonstrations.
- Re-run optimizers after upgrading DSPy or changing models; old optimized state may not fit.
- DSPy caches responses, so a re-run can look identical and cost nothing.
