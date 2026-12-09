"""Questionnaires: one set of questions for one document, many documents, online or as a batch."""

import json
from pathlib import Path
from typing import Any

import httpx2
import pytest

from inola_sdk import Choice, InolaError, Noul, Questionnaire
from tests.conftest import ClientFactory
from tests.helpers import request_body
from tests.test_batches import BATCH, FILE

INFER = {
    "id": "r1",
    "model": "test-model",
    "version": "1.0",
    "output_schema_id": "decision.v1",
    "output": {"answers": {"billing": {"type": "noul", "noul": 0.9}}},
    "usage": {"input_tokens": 1, "output_tokens": 0, "tokens": 1, "latency_ms": 1},
}
REVIEW = Questionnaire({"billing": Noul(instructions="Billing?"), "tone": Choice(criteria={"calm": None, "angry": None})})


async def _call(value: Any) -> Any:
    return await value if hasattr(value, "__await__") else value


def test_questionnaire_is_a_read_only_mapping() -> None:
    assert list(REVIEW) == ["billing", "tone"] and len(REVIEW) == 2
    assert isinstance(REVIEW["billing"], Noul)
    assert list(REVIEW | {"extra": Noul(instructions="?")}) == ["billing", "tone", "extra"]
    assert list(REVIEW | Noul(instructions="?")) == ["billing", "tone", "question"]
    with pytest.raises(TypeError):
        REVIEW["x"] = Noul(instructions="?")  # pyrefly: ignore[unsupported-operation]
    with pytest.raises(InolaError, match="At least one"):
        Questionnaire({})
    with pytest.raises(InolaError, match="no criteria"):
        Questionnaire({"t": {"type": "choice", "criteria": {}}})


def test_questionnaire_round_trips_through_a_file(tmp_path: Path) -> None:
    path = tmp_path / "review.json"
    REVIEW.save(path)
    loaded = Questionnaire.load(path)
    assert json.loads(path.read_text()) == REVIEW.to_dict() == loaded.to_dict()
    assert REVIEW.to_dict()["billing"] == {"type": "noul", "instructions": "Billing?"}


async def test_infer_takes_a_questionnaire_or_a_lone_question(clients: ClientFactory) -> None:
    bodies: list[dict[str, Any]] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        bodies.append(request_body(request))
        return httpx2.Response(200, json=INFER)

    client = clients(handler)
    await _call(client.infer("text", REVIEW))
    await _call(client.infer("text", Noul(instructions="Billing?")))
    await _call(client.infer("text", {"billing": Noul(instructions="Billing?"), "tone": Choice(criteria={"calm": None, "angry": None})}))
    assert bodies[0] == bodies[2]
    assert bodies[1]["input"]["questions"] == {"question": {"type": "noul", "instructions": "Billing?"}}


async def test_infer_many_online(clients: ClientFactory) -> None:
    states: list[object] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        states.append(request_body(request)["input"]["state"])
        return httpx2.Response(200, json=INFER)

    client = clients(handler)
    as_list = await _call(client.infer_many(["a", "b"], REVIEW))
    as_dict = await _call(client.infer_many({"x": "a", "y": "b"}, REVIEW))
    assert isinstance(as_list, list) and len(as_list) == 2
    assert isinstance(as_dict, dict) and list(as_dict) == ["x", "y"]
    assert sorted(map(str, states)) == ["a", "a", "b", "b"]


async def test_infer_many_batch(clients: ClientFactory) -> None:
    seen: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        return httpx2.Response(200, json=BATCH if request.url.path == "/v1/batches" else FILE)

    client = clients(handler)
    batch = await _call(client.infer_many({"doc-1": "a", "doc-2": "b"}, REVIEW, mode="batch", threshold=0.5))
    assert getattr(batch, "id") == "batch_1"
    assert [r.url.path for r in seen] == ["/v1/files", "/v1/batches"]
    jsonl = seen[0].content.split(b"\r\n\r\n", 2)[2].rsplit(b"\r\n--", 1)[0]
    rows = [json.loads(row) for row in jsonl.splitlines()]
    assert [row["custom_id"] for row in rows] == ["doc-1", "doc-2"]
    assert rows[0]["body"]["input"]["questions"] == REVIEW.to_dict()
    assert rows[0]["body"]["options"] == {"threshold": 0.5}
    assert json.loads(seen[1].content)["input_file_id"] == "file_1"


async def test_batches_lines_number_a_sequence(clients: ClientFactory) -> None:
    client = clients(lambda request: pytest.fail("nothing may be sent"))
    lines = client.batches.lines(["a", "b"], REVIEW)
    assert [line["custom_id"] for line in lines] == ["0", "1"]


async def test_many_rejects_bad_input(clients: ClientFactory) -> None:
    client = clients(lambda request: pytest.fail("nothing may be sent"))
    with pytest.raises(InolaError, match="mapping of ids"):
        await _call(client.infer_many("one text", REVIEW))
    with pytest.raises(InolaError, match="At least one input"):
        await _call(client.infer_many([], REVIEW))
    with pytest.raises(InolaError, match="mode"):
        await _call(client.infer_many(["a"], REVIEW, mode="soon"))  # pyrefly: ignore[no-matching-overload]
    with pytest.raises(InolaError, match="mapping of ids"):
        client.batches.lines("one text", REVIEW)
