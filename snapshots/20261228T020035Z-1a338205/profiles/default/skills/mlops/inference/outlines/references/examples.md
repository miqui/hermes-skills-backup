# Examples

Checked against Outlines 1.3.3 on 2026-12-26.

## Setup: load once

Later blocks reuse `model`, `generator_for` and `extract`. Replace `org/model-name` with a current model you trust.

```python
from functools import lru_cache

import outlines
from outlines import Generator
from pydantic import BaseModel, ValidationError
from transformers import AutoModelForCausalLM, AutoTokenizer

MODEL = "org/model-name"
model = outlines.from_transformers(
    AutoModelForCausalLM.from_pretrained(MODEL),
    AutoTokenizer.from_pretrained(MODEL),
)

@lru_cache(maxsize=32)
def generator_for(output_type):
    return Generator(model, output_type)  # compiles the constraint once per type

def extract(schema: type[BaseModel], prompt: str, max_new_tokens: int = 300, attempts: int = 2):
    """Generate and validate; retry with a larger budget, then raise."""
    for attempt in range(attempts):
        raw = generator_for(schema)(prompt, max_new_tokens=max_new_tokens * 2**attempt)
        try:
            return schema.model_validate_json(raw)
        except ValidationError:
            if attempt == attempts - 1:
                raise
```

## Information Extraction

```python
from typing import Literal, Optional

from pydantic import BaseModel, Field

class Entity(BaseModel):
    name: str
    type: Literal["PERSON", "ORGANIZATION", "LOCATION"]

class Document(BaseModel):
    title: str
    author: Optional[str] = None
    entities: list[Entity] = Field(max_length=10)

text = "Tim Cook met Satya Nadella at Microsoft headquarters in Redmond."
document = extract(Document, f"Extract the title, author and entities as JSON.\n\nText: {text}")
for entity in document.entities:
    print(entity.name, entity.type)
```

## Classification

```python
from typing import Literal

from outlines.types import Choice

sentiment = generator_for(Literal["positive", "negative", "neutral"])
print(sentiment("Review: 'Okay, nothing special.' Sentiment: ", max_new_tokens=10))

# Categories known only at run time
categories = ["billing", "technical", "account"]
route = Generator(model, Choice(categories))
label = route("Message: 'I was charged twice.' Category: ", max_new_tokens=10)
if label not in categories:  # truncation can cut a label short
    raise ValueError(f"incomplete label: {label!r}")
```

## Regex and Numbers

```python
import re

from outlines.types import Regex

phone = r"\d{3}-\d{3}-\d{4}"
number = Generator(model, Regex(phone))("Make up a phone number: ", max_new_tokens=20)
if not re.fullmatch(phone, number):
    raise ValueError("truncated output")

year = int(Generator(model, int)("The first Moon landing was in the year ", max_new_tokens=8))
```

A truncated integer still parses as a shorter number, so give the limit ample room and range-check the value.

## Generated Code and SQL

A schema controls the shape only. Review the text; never execute it automatically.

```python
from typing import Literal

from pydantic import BaseModel, Field

class Query(BaseModel):
    table: Literal["users", "orders"]
    columns: list[Literal["id", "name", "total"]] = Field(min_length=1, max_length=3)
    limit: int

query = extract(Query, "Return a query plan as JSON for: show five user names.")
limit = min(max(query.limit, 1), 100)  # numeric bounds are not enforced during generation
sql = f"SELECT {', '.join(query.columns)} FROM {query.table} LIMIT {limit}"
```

Every identifier above comes from a closed `Literal`, so the application assembles the statement.

## Batch Processing

The transformers backend supports batching; llama.cpp and vLLM server models do not.

```python
from pydantic import BaseModel, ValidationError

class Person(BaseModel):
    name: str
    age: int

prompts = [f"Return as JSON: {text}" for text in ["John is 30.", "Alice is 25."]]
results = generator_for(Person).batch(prompts, max_new_tokens=100)

people, failed = [], []
for prompt, raw in zip(prompts, results):
    try:
        people.append(Person.model_validate_json(raw))
    except ValidationError:
        failed.append(prompt)
```

## Logging Failures

Log that validation failed, not the raw text, when inputs may hold personal data.

```python
import logging

from pydantic import BaseModel, ValidationError

class Invoice(BaseModel):
    number: str
    total: float

try:
    invoice = extract(Invoice, "Return as JSON: invoice A-17, total 99.50 EUR.")
except ValidationError as error:
    logging.warning("extraction failed: %d validation errors", error.error_count())
```
