# Custom Tasks

Complete guide to creating domain-specific evaluation tasks in lm-evaluation-harness.

## Overview

Custom tasks allow you to evaluate models on your own datasets and metrics. Tasks are defined using YAML configuration files with optional Python utilities for complex logic.

**Why create custom tasks**:
- Evaluate on proprietary/domain-specific data
- Test specific capabilities not covered by existing benchmarks
- Create evaluation pipelines for internal models
- Reproduce research experiments

## Quick Start

### Minimal Custom Task

Create `my_tasks/simple_qa.yaml`:

```yaml
task: simple_qa
dataset_path: json
dataset_kwargs:
  data_files:
    test: data/simple_qa.jsonl
test_split: test
output_type: generate_until
doc_to_text: "Question: {{question}}\nAnswer:"
doc_to_target: "{{answer}}"
metric_list:
  - metric: exact_match
    aggregation: mean
    higher_is_better: true
```

`dataset_path` is a Hugging Face dataset name or a loader (`json`, `csv`, `parquet`), not a file path. Relative paths in `data_files` start at the directory where you run `lm_eval`.

**Run it**:
```bash
lm_eval --model hf \
  --model_args pretrained=meta-llama/Llama-2-7b-hf \
  --tasks simple_qa \
  --include_path my_tasks/
```

## Task Configuration Reference

### Essential Fields

```yaml
# Task identification
task: my_custom_task           # Unique task name (required)
task_alias: "My Task"          # Display name
tag:                           # Tags for grouping
  - custom
  - domain_specific

# Dataset configuration
dataset_path: org/my_dataset   # HuggingFace dataset, or json/csv/parquet for local files
dataset_name: default          # Subset name (if applicable)
training_split: train
validation_split: validation
test_split: test

# Evaluation configuration
output_type: generate_until    # or loglikelihood, multiple_choice
num_fewshot: 5                 # Number of few-shot examples
fewshot_split: train           # Where they come from; keep it separate from the test split

# Prompt templates (Jinja2)
doc_to_text: "Question: {{question}}"
doc_to_target: "{{answer}}"

# Metrics
metric_list:
  - metric: exact_match
    aggregation: mean
    higher_is_better: true

# Metadata
metadata:
  version: 1.0
```

### Output Types

**`generate_until`**: Free-form generation
```yaml
output_type: generate_until
generation_kwargs:
  max_gen_toks: 256
  until:
    - "\n"
    - "."
  temperature: 0.0
```

**`loglikelihood`**: Compute log probability of targets
```yaml
output_type: loglikelihood
# Used for perplexity, classification
```

**`multiple_choice`**: Choose from options
```yaml
output_type: multiple_choice
doc_to_choice: "{{choices}}"  # List of choices
```

## Data Formats

### Local JSONL File

`data/my_data.jsonl`:
```json
{"question": "What is 2+2?", "answer": "4"}
{"question": "Capital of France?", "answer": "Paris"}
```

**Task config**:
```yaml
dataset_path: json
dataset_kwargs:
  data_files:
    test: data/my_data.jsonl
test_split: test
```

### HuggingFace Dataset

```yaml
dataset_path: rajpurkar/squad
dataset_name: plain_text
test_split: validation
```

### CSV File

`data/my_data.csv`:
```csv
question,answer,category
What is 2+2?,4,math
Capital of France?,Paris,geography
```

**Task config**:
```yaml
dataset_path: csv
dataset_kwargs:
  data_files:
    test: data/my_data.csv
test_split: test
```

## Prompt Engineering

Do not end `doc_to_text` with whitespace, because the harness adds `target_delimiter` (a space) before the target. In multi-line templates use `|-`, not `|`, to drop the final newline.

### Simple Template

```yaml
doc_to_text: "Question: {{question}}\nAnswer:"
doc_to_target: "{{answer}}"
```

### Conditional Logic

```yaml
doc_to_text: |-
  {% if context %}
  Context: {{context}}
  {% endif %}
  Question: {{question}}
  Answer:
```

### Multiple Choice

```yaml
doc_to_text: |-
  Question: {{question}}
  A. {{choices[0]}}
  B. {{choices[1]}}
  C. {{choices[2]}}
  D. {{choices[3]}}
  Answer:

doc_to_target: "{{ 'ABCD'[answer_idx] }}"
doc_to_choice: ["A", "B", "C", "D"]
```

### Few-Shot Formatting

```yaml
fewshot_delimiter: "\n\n"        # Between examples
target_delimiter: " "            # Between question and answer
doc_to_text: "Q: {{question}}"
doc_to_target: "A: {{answer}}"
```

## Custom Python Functions

For complex logic, use Python functions in `utils.py`.

### Create `my_tasks/utils.py`

```python
def process_docs(dataset):
    """Preprocess documents."""
    def _process(doc):
        # Custom preprocessing
        doc["question"] = doc["question"].strip().lower()
        return doc

    return dataset.map(_process)

def doc_to_text(doc):
    """Custom prompt formatting."""
    context = doc.get("context", "")
    question = doc["question"]

    if context:
        return f"Context: {context}\nQuestion: {question}\nAnswer:"
    return f"Question: {question}\nAnswer:"

def doc_to_target(doc):
    """Custom target extraction."""
    return doc["answer"].strip().lower()

def aggregate_scores(items):
    """Custom metric aggregation."""
    correct = sum(1 for item in items if item == 1.0)
    total = len(items)
    return correct / total if total > 0 else 0.0
```

### Use in Task Config

```yaml
task: my_custom_task
dataset_path: json
dataset_kwargs:
  data_files:
    test: data/my_data.jsonl
test_split: test
output_type: generate_until

# Use Python functions
process_docs: !function utils.process_docs
doc_to_text: !function utils.doc_to_text
doc_to_target: !function utils.doc_to_target

metric_list:
  - metric: exact_match
    aggregation: !function utils.aggregate_scores
    higher_is_better: true
```

## Real-World Examples

### Example 1: Domain QA Task

**Goal**: Evaluate medical question answering.

`medical_qa/medical_qa.yaml`:
```yaml
task: medical_qa
dataset_path: json
dataset_kwargs:
  data_files:
    test: data/medical_qa.jsonl
    train: data/medical_qa_fewshot.jsonl
test_split: test
fewshot_split: train
output_type: generate_until
num_fewshot: 3

doc_to_text: |-
  Medical Question: {{question}}
  Context: {{context}}
  Answer (be concise):

doc_to_target: "{{answer}}"

generation_kwargs:
  max_gen_toks: 100
  until:
    - "\n\n"
  temperature: 0.0

metric_list:
  - metric: exact_match
    aggregation: mean
    higher_is_better: true
    ignore_case: true   # the filter below lowercases only the prediction
  - metric: !function utils.medical_f1
    aggregation: mean
    higher_is_better: true

filter_list:
  - name: lowercase
    filter:
      - function: lowercase
      - function: remove_whitespace
      - function: take_first

metadata:
  version: 1.0
  domain: medical
```

`medical_qa/utils.py`:
```python
import re

def medical_f1(predictions, references):
    """Custom F1 for medical terms."""
    pred_terms = set(extract_medical_terms(predictions[0]))
    ref_terms = set(extract_medical_terms(references[0]))

    if not pred_terms and not ref_terms:
        return 1.0
    if not pred_terms or not ref_terms:
        return 0.0

    tp = len(pred_terms & ref_terms)
    fp = len(pred_terms - ref_terms)
    fn = len(ref_terms - pred_terms)

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0

    return 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0

def extract_medical_terms(text):
    """Extract medical terminology."""
    # Placeholder: replace with a real term list or tagger.
    # The filter lowercases the prediction, so compare in lower case.
    return re.findall(r"[a-z]{4,}", text.lower())
```

### Example 2: Code Evaluation

`code_eval/python_challenges.yaml`:
```yaml
task: python_challenges
dataset_path: json
dataset_kwargs:
  data_files:
    test: data/python_problems.jsonl
test_split: test
output_type: generate_until
unsafe_code: true   # makes lm_eval require --confirm_run_unsafe_code
num_fewshot: 0

doc_to_text: |-
  Write a Python function to solve:
  {{problem_statement}}

  Function signature:
  {{function_signature}}

doc_to_target: "{{test_code}}"   # assert statements that call the function

generation_kwargs:
  max_gen_toks: 512
  until:
    - "\n```"
  temperature: 0.0

metric_list:
  - metric: !function utils.pass_at_1
    aggregation: mean
    higher_is_better: true

metadata:
  version: 1.0
```

`code_eval/utils.py`:
```python
import evaluate

code_eval = evaluate.load("code_eval")

def pass_at_1(references, predictions):
    """Run the generated code against the tests in the reference."""
    scores, _ = code_eval.compute(
        references=references,
        predictions=[[code] for code in predictions],
        k=[1],
    )
    return scores["pass@1"]
```

`code_eval` runs model-written code as your user. Its timeout is not a sandbox. Run the task in a container or VM without credentials, then set `HF_ALLOW_CODE_EVAL=1` and pass `--confirm_run_unsafe_code`.

### Example 3: Instruction Following

`instruction_eval/instruction_eval.yaml`:
```yaml
task: instruction_following
dataset_path: json
dataset_kwargs:
  data_files:
    test: data/instructions.jsonl
test_split: test
output_type: generate_until
num_fewshot: 0

doc_to_text: "Instruction: {{instruction}}\nResponse:"
doc_to_target: "{{expected_response}}"

generation_kwargs:
  max_gen_toks: 256
  until: ["\nInstruction:"]
  temperature: 0.0

# Returns one value for each metric in metric_list
process_results: !function utils.process_results

metric_list:
  - metric: constraints_met
    aggregation: mean
    higher_is_better: true
  - metric: exact_answer
    aggregation: mean
    higher_is_better: true
```

One row of `data/instructions.jsonl`:
```json
{"instruction": "Name a primary colour in one word.", "expected_response": "Red", "constraints": [{"type": "max_words", "value": 1}, {"type": "contains", "value": "red"}]}
```

`instruction_eval/utils.py`:
```python
def process_results(doc, results):
    """Score one document. `results[0]` is the generated text."""
    response = results[0]
    checks = [verify_constraint(response, c) for c in doc["constraints"]]
    return {
        "constraints_met": sum(checks) / len(checks) if checks else 1.0,
        "exact_answer": float(response.strip() == doc["expected_response"]),
    }

def verify_constraint(response, constraint):
    """Verify a single constraint."""
    kind, value = constraint["type"], constraint["value"]
    if kind == "min_words":
        return len(response.split()) >= int(value)
    if kind == "max_words":
        return len(response.split()) <= int(value)
    if kind == "contains":
        return str(value).lower() in response.lower()
    # An unknown constraint must not count as a pass
    raise ValueError(f"Unknown constraint type: {kind}")
```

Use `process_results` when a metric needs other fields of the document. A function in `metric_list` receives only `references` and `predictions`.

## Advanced Features

### Output Filtering

```yaml
filter_list:
  - name: extract_answer
    filter:
      - function: regex
        regex_pattern: "Answer: (.*)"   # returns the captured group
      - function: lowercase
      - function: remove_whitespace
      - function: take_first          # without this the metric receives a list
```

### Multiple Metrics

```yaml
metric_list:
  - metric: exact_match
    aggregation: mean
    higher_is_better: true
  - metric: f1
    aggregation: mean
    higher_is_better: true
  - metric: bleu
    aggregation: mean
    higher_is_better: true
```

### Task Groups

Create `my_tasks/_default.yaml`:
```yaml
group: my_eval_suite
task:
  - simple_qa
  - medical_qa
  - python_challenges
```

**Run entire suite**:
```bash
lm_eval --model hf \
  --model_args pretrained=meta-llama/Llama-2-7b-hf \
  --tasks my_eval_suite \
  --include_path my_tasks/
```

## Testing Your Task

### Validate Configuration

```bash
# Check that the task is found and its config is valid, without a model
lm-eval validate --tasks my_custom_task --include_path my_tasks/

# Run on 5 samples and print the first prompts
lm_eval --model hf \
  --model_args pretrained=gpt2 \
  --tasks my_custom_task \
  --include_path my_tasks/ \
  --limit 5 \
  --write_out
```

### Debug Mode

```bash
lm_eval --model hf \
  --model_args pretrained=gpt2 \
  --tasks my_custom_task \
  --include_path my_tasks/ \
  --limit 1 \
  --output_path debug/ \
  --log_samples
```

`--log_samples` saves the inputs and outputs and needs `--output_path`.

## Best Practices

1. **Start simple**: Test with minimal config first
2. **Version your tasks**: Use `metadata.version`
3. **Document your metrics**: Explain custom metrics in comments
4. **Test with multiple models**: Ensure robustness
5. **Validate on known examples**: Include sanity checks
6. **Use filters carefully**: Can hide errors
7. **Handle edge cases**: Empty strings, missing fields

## Common Patterns

### Classification Task

```yaml
output_type: multiple_choice
doc_to_text: "Text: {{text}}\nLabel:"
doc_to_choice: ["negative", "positive"]
doc_to_target: label   # index into doc_to_choice, or the choice text
metric_list:
  - metric: acc
    aggregation: mean
```

### Perplexity Evaluation

```yaml
output_type: loglikelihood_rolling
doc_to_text: ""
doc_to_target: "{{text}}"   # the text that is scored
metric_list:
  - metric: word_perplexity
  - metric: bits_per_byte
```

### Ranking Task

```yaml
output_type: multiple_choice
doc_to_text: "Query: {{query}}\nPassage: {{passage}}\nRelevant:"
doc_to_choice: ["No", "Yes"]
doc_to_target: relevant   # 0 or 1
metric_list:
  - metric: acc
    aggregation: mean
```

## Troubleshooting

**"Task not found"**: Check `--include_path` and task name

**Empty results**: Verify `doc_to_text` and `doc_to_target` templates

**Metric errors**: Ensure metric names are correct (exact_match, not exact-match)

**Filter issues**: Test filters with `--log_samples`

**Python function not found**: Check `!function module.function_name` syntax

## References

- Task system: EleutherAI/lm-evaluation-harness docs
- Example tasks: `lm_eval/tasks/` directory
- TaskConfig: `lm_eval/config/task.py`
