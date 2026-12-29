# JSON Generation

Checked against Outlines 1.3.3 and outlines-core 0.2.14 on 2026-12-26.

All blocks assume `model` is a loaded Outlines model (see `backends.md`). The token argument below is the transformers one, `max_new_tokens`; use `max_tokens` with llama.cpp.

## Basic Pattern

```python
from outlines import Generator
from pydantic import BaseModel, ValidationError

class Product(BaseModel):
    name: str
    price: float
    in_stock: bool

generator = Generator(model, Product)
raw = generator("Return the product as JSON: iPhone 15, $999, available.", max_new_tokens=200)
try:
    product = Product.model_validate_json(raw)
except ValidationError as error:
    print("truncated or invalid:", error)
```

The examples below show the success path; wrap parsing the same way in real code.

## What the Default Backend Enforces

Measured with `outlines_core` 0.2.14, the default for local JSON schemas. A vLLM server or hosted API applies its own rules.

| Constraint | Enforced during generation |
|---|---|
| Field names, types, required fields, no extra keys | yes |
| `Literal`, `Enum` | yes |
| `min_length`, `max_length` on strings and lists | yes |
| `pattern` | yes, but **ignored if the field also sets a string length** |
| `gt`, `ge`, `lt`, `le`, `multiple_of` | **no** |
| Untyped fields (`Any`) | schema is rejected |
| Recursive models | nesting is capped (3 levels below the root) |
| Custom Pydantic validators | no (Python code is not part of the schema) |

None of this protects against truncation at the token limit.

## Optional Fields, Enums, Unions and Nesting

```python
from enum import Enum
from typing import Literal, Optional, Union

from outlines import Generator
from pydantic import BaseModel, Field

class Status(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"

class Address(BaseModel):
    city: str
    country: str

class Email(BaseModel):
    kind: Literal["email"]
    address: str

class Phone(BaseModel):
    kind: Literal["phone"]
    number: str

class Application(BaseModel):
    applicant: str
    status: Status
    priority: Literal["low", "medium", "high"]
    address: Address
    contact: Union[Email, Phone]
    note: Optional[str] = None
    tags: list[str] = Field(min_length=1, max_length=5)
    scores: dict[str, int]

generator = Generator(model, Application)
raw = generator("Return a sample job application as JSON.", max_new_tokens=500)
application = Application.model_validate_json(raw)
print(application.status, application.address.city)
```

Keep schemas shallow and lists bounded; large outputs are the ones that hit the token limit.

## Lists at the Top Level

```python
from outlines import Generator
from pydantic import BaseModel, TypeAdapter

class Person(BaseModel):
    name: str
    age: int

generator = Generator(model, list[Person])
raw = generator("List two fictional people as JSON.", max_new_tokens=300)
people = TypeAdapter(list[Person]).validate_json(raw)
```

## Raw JSON Schema

Wrap a schema dict or string in `JsonSchema`. Validate the result yourself.

```python
import json

import jsonschema
from outlines import Generator
from outlines.types import JsonSchema

schema = {
    "type": "object",
    "properties": {"name": {"type": "string"}, "age": {"type": "integer", "minimum": 0}},
    "required": ["name", "age"],
}

generator = Generator(model, JsonSchema(schema))
raw = generator("Return a person as JSON.", max_new_tokens=100)
data = json.loads(raw)
jsonschema.validate(data, schema)  # checks "minimum", which generation ignores
```

## Recursive Models

```python
from typing import Optional

from outlines import Generator
from pydantic import BaseModel

class Node(BaseModel):
    value: int
    child: Optional["Node"] = None

Node.model_rebuild()
generator = Generator(model, Node)
tree = Node.model_validate_json(generator("Return a small chain as JSON.", max_new_tokens=300))
```

The default backend cannot produce nesting beyond its depth cap. Flatten the data (for example, nodes with parent IDs) when depth is unbounded.

## Checks Belong After Generation

```python
from outlines import Generator
from pydantic import BaseModel, Field, ValidationError, field_validator

class Order(BaseModel):
    quantity: int = Field(gt=0)
    email: str

    @field_validator("email")
    @classmethod
    def has_at(cls, value: str) -> str:
        if "@" not in value:
            raise ValueError("not an email address")
        return value

generator = Generator(model, Order)
try:
    order = Order.model_validate_json(generator("Return an order as JSON.", max_new_tokens=100))
except ValidationError as error:
    print(error)
```
