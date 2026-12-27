# DSPy Examples

Checked against DSPy 3.5.1 on 2026-12-26. Each block assumes an LM is configured:

```python
import dspy

dspy.configure(lm=dspy.LM("provider/model-name"))  # pick a current model
```

## RAG

`dspy.retrievers.Embeddings` does in-memory retrieval. Hosted embeddings need `pip install "dspy[numpy,openai]"`; `dspy.Embedder` also accepts your own callable. For an external vector store, write a function that returns a list of passages.

```python
import dspy
from dspy.retrievers import Embeddings
from dspy.teleprompt import BootstrapFewShot

docs = [
    "DSPy programs are built from signatures and modules.",
    "Optimizers tune prompts or weights against a metric.",
    "Blade Runner is based on a novel by Philip K. Dick.",
]
retriever = Embeddings(corpus=docs, embedder=dspy.Embedder("openai/<embedding-model>"), k=2)

def search_docs(query: str) -> list[str]:
    return retriever(query).passages

class RAG(dspy.Module):
    def __init__(self):
        super().__init__()
        self.respond = dspy.ChainOfThought("context: list[str], question -> answer")

    def forward(self, question):
        return self.respond(context=search_docs(question), question=question)

rag = RAG()
print(rag(question="What do DSPy optimizers do?").answer)

trainset = [
    dspy.Example(question="Who wrote the novel behind Blade Runner?", answer="Philip K. Dick").with_inputs("question"),
]

def contains_answer(example, pred, trace=None):
    return example.answer.lower() in pred.answer.lower()

optimized_rag = BootstrapFewShot(metric=contains_answer).compile(rag, trainset=trainset)
```

### Multi-hop

```python
import dspy

class MultiHop(dspy.Module):
    def __init__(self, search, hops=2):
        super().__init__()
        self.search = search  # callable: query -> list of passages
        self.hops = hops
        self.next_query = dspy.ChainOfThought("question, notes: list[str] -> search_query")
        self.respond = dspy.ChainOfThought("question, notes: list[str] -> answer")

    def forward(self, question):
        notes = []
        for _ in range(self.hops):
            query = self.next_query(question=question, notes=notes).search_query
            notes.extend(self.search(query))
        return self.respond(question=question, notes=notes)

def search(query: str) -> list[str]:
    return [f"(passage for {query})"]

print(MultiHop(search)(question="Who wrote the book that inspired Blade Runner?").answer)
```

## Agent with a fixed lookup tool

A lookup table cannot execute anything, whatever the model sends. For arithmetic use the AST calculator in `modules.md`; never `eval()` model text.

```python
import dspy

POPULATION = {"atlantis": 67_000_000, "lilliput": 1_000}

def population(country: str) -> str:
    """Return the population of a country in the local table."""
    value = POPULATION.get(country.strip().lower())
    return str(value) if value is not None else "unknown country"

class Research(dspy.Signature):
    """Answer questions using the available tools."""
    question: str = dspy.InputField()
    answer: str = dspy.OutputField()

agent = dspy.ReAct(Research, tools=[population], max_iters=5)
print(agent(question="How many people live in Lilliput?").answer)
```

## Classification

`Literal` restricts what DSPy will accept when it parses the reply; handle parse failures as errors.

```python
from typing import Literal

import dspy
from dspy.teleprompt import BootstrapFewShot

class Sentiment(dspy.Signature):
    """Classify the sentiment of a product review."""
    text: str = dspy.InputField()
    sentiment: Literal["positive", "negative", "neutral"] = dspy.OutputField()

classifier = dspy.Predict(Sentiment)

trainset = [
    dspy.Example(text="I love this!", sentiment="positive").with_inputs("text"),
    dspy.Example(text="Terrible experience", sentiment="negative").with_inputs("text"),
]

def accuracy(example, pred, trace=None):
    return example.sentiment == pred.sentiment

optimizer = BootstrapFewShot(metric=accuracy, max_bootstrapped_demos=2)
tuned = optimizer.compile(classifier, trainset=trainset)
print(tuned(text="This product is amazing!").sentiment)
```

## Structured Extraction

Use a Pydantic type as the output annotation; no special predictor class is needed.

```python
import dspy
from pydantic import BaseModel, Field

class Person(BaseModel):
    name: str = Field(description="Full name")
    age: int = Field(description="Age in years")
    occupation: str = Field(description="Job title")

class ExtractPerson(dspy.Signature):
    """Extract the person described in the text."""
    text: str = dspy.InputField()
    person: Person = dspy.OutputField()

extract = dspy.Predict(ExtractPerson)
person = extract(text="Jane Smith, 42, is a neuroscientist.").person
print(person.name, person.age, person.occupation)
```

## Chat with per-session history

Keep turns in a `dspy.History` owned by the caller. A module instance is shared by all callers, and `Module.history` is reserved for LM call records.

```python
import dspy

class Reply(dspy.Signature):
    """Answer a customer support message."""
    history: dspy.History = dspy.InputField()
    message: str = dspy.InputField()
    response: str = dspy.OutputField()

class SupportBot(dspy.Module):
    def __init__(self):
        super().__init__()
        self.reply = dspy.Predict(Reply)

    def forward(self, message, history):
        return self.reply(message=message, history=history)

bot = SupportBot()
sessions: dict[str, list[dict]] = {}

def handle(session_id: str, message: str) -> str:
    turns = sessions.setdefault(session_id, [])
    response = bot(message=message, history=dspy.History(messages=list(turns))).response
    turns.append({"message": message, "response": response})
    return response

print(handle("user-a", "I can't log in"))
print(handle("user-a", "I already reset my password"))
```

Derive `session_id` from an authenticated identity, never from message text. For personal data also call `dspy.configure_cache(enable_disk_cache=False)`.

## Output Check Loop

```python
import dspy

def short_enough(args, pred) -> float:
    return 1.0 if len(pred.summary.split()) <= 30 else 0.0

summarize = dspy.Refine(
    dspy.ChainOfThought("text -> summary"), N=3, reward_fn=short_enough, threshold=1.0
)
print(summarize(text="DSPy programs are built from signatures and modules.").summary)
```
