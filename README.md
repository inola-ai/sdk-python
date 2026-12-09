# Inola Python SDK

Python client for the [Inola API](https://inola.ai): typed decisions in the System One format, with sync and
async clients, retries and typed errors.

> Not published yet. Install from the repository until the first release.

## Usage

Set `INOLA_API_KEY`, then:

```python
from inola_sdk import Choice, InolaClient, Noul

with InolaClient() as client:
    response = client.infer(
        model="MODEL",  # a name from client.models.list()
        state={"document": "I was charged twice. Please fix this ASAP."},
        questions={
            "billing": Noul(instructions="Is this ticket about billing?"),
            "category": Choice(criteria={"billing": None, "technical": None, "other": None}),
        },
    )

print(response.version, response.nouls["billing"].noul)
print(response.choices["category"].choice)
```

`infer` calls `POST /v1/infer`. `system_one` sends the same questions in the System One form (`POST /v1/systemone`),
and `detect(text, model=...)` asks a detector for a verdict.

There is no default model. Pass `model=` on each call, or set `INOLA_DEFAULT_MODEL` (or `InolaClient(model=...)`) to use one for every call that names none. `client.models.list()` shows the available names. `detect` always takes `model=`.

### Unsure

A question of any type can ask for the probability that the model is unsure. It is off unless you set it, and the
main fields keep their usual meaning either way:

```python
Noul(instructions="Is this ticket about billing?", allow_unsure=True)
# response.nouls["billing"].unsure, .probabilities_with_unsure
```

### Batches

Many `infer` requests answered within 24 hours: build the lines, upload them as a file, create a batch, and read
the results once it is done.

```python
from inola_sdk import InolaClient, Noul

client = InolaClient()
question = {"billing": Noul(instructions="Is this ticket about billing?")}
lines = [client.batches.line(str(i), text, question, model="MODEL") for i, text in enumerate(tickets)]
batch = client.batches.create(client.files.create(lines).id)

batch = client.batches.retrieve(batch.id)  # later
if batch.done:
    for result in client.batches.results(batch):
        print(result.custom_id, result.response.nouls["billing"].noul if result.response else result.error)
```

`files.create` also takes a path to a JSONL file or its bytes. `batches.list`, `batches.cancel`, `files.list`,
`files.retrieve`, `files.content` and `files.delete` cover the rest of `/v1/files` and `/v1/batches`.

## Settings

| environment variable | meaning |
|---|---|
| `INOLA_API_KEY` | API key |
| `INOLA_BASE_URL` | API address, `https://api.inola.ai` by default |
| `INOLA_DEFAULT_MODEL` | model used by `system_one` calls that name none; unset by default |
| `INOLA_LOG_LEVEL` | logging level of the `inola_sdk` logger |

## License

MIT. Portions derive from typesafe-sdk (MIT); see `LICENSE` and `NOTICE`.
