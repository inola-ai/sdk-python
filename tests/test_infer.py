"""`infer`: `POST /v1/infer`, the API's one inference endpoint."""

import httpx2
import pytest
from pydantic_core import from_json

from inola_sdk import AsyncInolaClient, Choice, InolaError, Noul, Score
from tests.conftest import ClientFactory

RESPONSE = {
    "id": "req_01",
    "model": "decider-mini",
    "version": "1.4.0",
    "output_schema_id": "decision.v1",
    "output": {
        "answers": {
            "billing": {"type": "noul", "noul": 0.95, "allow_unsure": False},
            "topic": {
                "type": "choice",
                "choice": "billing",
                "confidence": 0.99,
                "probabilities": {"billing": 0.99, "other": 0.01},
                "allow_unsure": True,
                "unsure": 0.004,
                "probabilities_with_unsure": {"billing": 0.986, "other": 0.01, "unsure": 0.004},
            },
            "urgency": {
                "type": "score",
                "score": 1.2,
                "confidence": 0.7,
                "legend": {"0": "low", "1": "mid", "2": "high"},
                "probabilities": {"0": 0.1, "1": 0.6, "2": 0.3},
            },
        }
    },
    "usage": {"input_tokens": 10, "output_tokens": 0, "tokens": 10, "latency_ms": 37},
    "created_at": "2026-12-04T13:28:38Z",
}


async def _infer(client: object, *args: object, **kwargs: object):
    call = client.infer(*args, **kwargs)  # type: ignore[attr-defined]
    return await call if hasattr(call, "__await__") else call


async def test_infer_sends_and_parses(clients: ClientFactory) -> None:
    seen: dict[str, object] = {}

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen["url"] = str(request.url)
        seen["body"] = from_json(request.content)
        return httpx2.Response(200, json=RESPONSE, headers={"x-request-id": "req_01"})

    result = await _infer(
        clients(handler),
        {"message": "I was charged twice."},
        {
            "billing": Noul(instructions="Is this about billing?"),
            "topic": Choice(criteria={"billing": None, "other": None}, allow_unsure=True),
            "urgency": Score(criteria=["low", "mid", "high"], allow_unsure=False),
        },
        model="decider-mini",
        version="1.4.0",
    )
    assert seen["url"] == "https://api.inola.ai/v1/infer"
    assert seen["body"] == {
        "model": "decider-mini",
        "version": "1.4.0",
        "input": {
            "state": {"message": "I was charged twice."},
            "questions": {
                "billing": {"type": "noul", "instructions": "Is this about billing?"},
                "topic": {"type": "choice", "criteria": {"billing": None, "other": None}, "allow_unsure": True},
                "urgency": {"type": "score", "criteria": ["low", "mid", "high"], "allow_unsure": False},
            },
        },
    }
    assert result.model == "decider-mini"
    assert result.version == "1.4.0"
    assert result.output_schema_id == "decision.v1"
    assert result.usage.tokens == 10
    assert result.usage.latency_ms == 37
    assert result.nouls["billing"].noul == 0.95
    assert result.choices["topic"].unsure == 0.004
    assert result.choices["topic"].probabilities_with_unsure == {"billing": 0.986, "other": 0.01, "unsure": 0.004}
    assert result.scores["urgency"].probabilities == {0: 0.1, 1: 0.6, 2: 0.3}
    assert result.scores["urgency"].unsure is None
    assert "unsure" not in result.scores["urgency"].model_dump()
    assert result.request_id == "req_01"


async def test_infer_uses_the_client_model(clients: ClientFactory) -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        body = from_json(request.content)
        assert body["model"] == "test-model"
        assert "questions" not in body["input"]
        return httpx2.Response(200, json=RESPONSE)

    await _infer(clients(handler), "text")


async def test_infer_requires_a_model(clients: ClientFactory) -> None:
    client = clients(lambda request: pytest.fail("Unexpected request"), model=None)
    with pytest.raises(InolaError, match="Model is required"):
        await _infer(client, "text")


async def test_models_retrieve(clients: ClientFactory) -> None:
    card = {"id": "decider-mini", "object": "model", "name": "decider-mini", "default_version": "1.4.0", "availability": "online"}

    def handler(request: httpx2.Request) -> httpx2.Response:
        assert str(request.url) == "https://api.inola.ai/v1/models/decider-mini"
        return httpx2.Response(200, json=card)

    client = clients(handler)
    model = await client.models.retrieve("decider-mini") if isinstance(client, AsyncInolaClient) else client.models.retrieve("decider-mini")
    assert model.name == "decider-mini"
    assert model.default_version == "1.4.0"
    assert model.description is None


async def test_models_list_reads_data(clients: ClientFactory) -> None:
    body = {"object": "list", "data": [{"id": "cordon-mini", "name": "cordon-mini", "availability": "online"}]}
    client = clients(lambda request: httpx2.Response(200, json=body))
    response = await client.models.list() if isinstance(client, AsyncInolaClient) else client.models.list()
    assert [m.name for m in response.models] == ["cordon-mini"]
