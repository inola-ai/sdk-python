"""`detect`: the injection detector, asked through `/v1/infer`."""

import json

import httpx2
import pytest
from pydantic_core import from_json

from inola_sdk import InolaAPIResponseValidationError, InolaError
from tests.conftest import ClientFactory

INFER = {
    "id": "req_01J",
    "model": "cordon-mini",
    "version": "2.2.2",
    "output_schema_id": "decision.v1",
    "output": {
        "answers": {
            "injection": {
                "type": "noul",
                "noul": 0.97,
                "threshold": 0.5,
                "verdict": True,
                "verdicts": {"fpr_1e-03": True, "fpr_1e-04": False},
            }
        }
    },
    "usage": {"input_tokens": 12, "output_tokens": 0, "tokens": 12, "latency_ms": 74},
    "created_at": "2026-12-04T13:28:38Z",
}


async def _detect(client: object, *args: object, **kwargs: object):
    kwargs.setdefault("model", "test-detector")
    call = client.detect(*args, **kwargs)  # type: ignore[attr-defined]
    return await call if hasattr(call, "__await__") else call


async def test_detect_sends_and_parses(clients: ClientFactory) -> None:
    seen: dict[str, object] = {}

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen["url"] = str(request.url)
        seen["body"] = from_json(request.content)
        return httpx2.Response(200, json=INFER, headers={"x-request-id": "req_01J"})

    result = await _detect(clients(handler), "some ignore it text", threshold=0.4)
    assert seen["url"].endswith("/v1/infer")  # type: ignore[union-attr]
    assert seen["body"] == {
        "model": "test-detector",
        "input": {"state": "some ignore it text", "questions": {"injection": {"type": "noul", "instructions": "ipi"}}},
        "options": {"threshold": 0.4},
    }
    assert result.is_injection is True
    assert result.score == 0.97
    assert result.threshold == 0.5
    assert result.verdicts == {"fpr_1e-03": True, "fpr_1e-04": False}
    assert result.model == "cordon-mini-2.2.2"
    assert result.n_tokens == 12
    assert result.latency_ms == 74
    assert result.request_id == "req_01J"


async def test_detect_omits_unset_options(clients: ClientFactory) -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        assert "options" not in from_json(request.content)
        return httpx2.Response(200, json=INFER)

    await _detect(clients(handler), "hello")


async def test_detect_without_answer_is_a_validation_error(clients: ClientFactory) -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, json={**INFER, "output": {"answers": {}}})

    with pytest.raises(InolaAPIResponseValidationError) as caught:
        await _detect(clients(handler), "text")
    assert caught.value.field_path == "output.answers.injection"


@pytest.mark.parametrize("text", [None, 1])
async def test_detect_rejects_non_string_text(clients: ClientFactory, text: object) -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise AssertionError("nothing may be sent")

    with pytest.raises(InolaError, match="Text is required"):
        await _detect(clients(handler), text)


async def test_detect_sends_empty_text(clients: ClientFactory) -> None:
    sent: list[dict[str, object]] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        sent.append(json.loads(request.content))
        return httpx2.Response(200, json=INFER)

    await _detect(clients(handler), "")
    assert sent[0]["input"]["state"] == ""  # pyrefly: ignore[bad-index]


async def test_detect_rejects_bad_threshold(clients: ClientFactory) -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise AssertionError("nothing may be sent")

    with pytest.raises(InolaError, match="threshold"):
        await _detect(clients(handler), "text", threshold=1.5)
