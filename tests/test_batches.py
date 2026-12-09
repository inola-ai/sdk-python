"""Batch mode: `files` and `batches`."""

import json
from pathlib import Path
from typing import Any

import httpx2
import pytest

from inola_sdk import AsyncInolaClient, InolaError, Noul
from tests.conftest import ClientFactory

FILE = {"id": "file_1", "object": "file", "bytes": 120, "created_at": 1, "filename": "in.jsonl", "purpose": "batch", "status": "processed", "expires_at": 9}
BATCH = {
    "id": "batch_1",
    "object": "batch",
    "status": "completed",
    "input_file_id": "file_1",
    "output_file_id": "file_out",
    "error_file_id": "file_err",
    "request_counts": {"total": 2, "completed": 1, "failed": 1},
    "usage": {"tokens": 16},
    "created_at": 1,
    "metadata": {"source": "test"},
    "some_future_field": True,
}
OUTPUT = {
    "id": "batch_1:1",
    "custom_id": "doc-1",
    "response": {
        "status_code": 200,
        "body": {
            "id": "batch_1:1",
            "model": "decider-mini",
            "version": "1.4.0",
            "output_schema_id": "decision.v1",
            "output": {"answers": {"billing": {"type": "noul", "noul": 0.9}}},
            "usage": {"input_tokens": 16, "output_tokens": 0, "tokens": 16, "latency_ms": 23},
        },
    },
    "error": None,
}
FAILED = {"id": "batch_1:2", "custom_id": "doc-2", "response": None, "error": {"code": "too_long", "message": "The text is too long."}}


async def _call(value: Any) -> Any:
    return await value if hasattr(value, "__await__") else value


async def test_line_and_upload(clients: ClientFactory, tmp_path: Path) -> None:
    seen: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        return httpx2.Response(200, json=FILE)

    client = clients(handler)
    line = client.batches.line("doc-1", "I was charged twice.", {"billing": Noul(instructions="Billing?")}, threshold=0.5)
    assert line == {
        "custom_id": "doc-1",
        "url": "/v1/infer",
        "body": {
            "model": "test-model",
            "input": {"state": "I was charged twice.", "questions": {"billing": {"type": "noul", "instructions": "Billing?"}}},
            "options": {"threshold": 0.5},
        },
    }
    uploaded = await _call(client.files.create([line, line]))
    assert uploaded.id == "file_1"
    request = seen[0]
    assert request.method == "POST" and str(request.url) == "https://api.inola.ai/v1/files"
    assert request.headers["content-type"].startswith("multipart/form-data; boundary=")
    body = request.content
    # `purpose` goes first, then the JSONL file.
    assert body.index(b'name="purpose"') < body.index(b'name="file"; filename="batch_input.jsonl"')
    jsonl = body.split(b"\r\n\r\n", 2)[2].rsplit(b"\r\n--", 1)[0]
    assert [json.loads(row) for row in jsonl.splitlines()] == [line, line]

    path = tmp_path / "mine.jsonl"
    path.write_bytes(b'{"custom_id":"a","body":{}}\n')
    await _call(client.files.create(path))
    assert b'filename="mine.jsonl"' in seen[1].content and b'{"custom_id":"a","body":{}}' in seen[1].content


async def test_line_and_upload_reject_bad_input(clients: ClientFactory) -> None:
    client = clients(lambda request: pytest.fail("nothing may be sent"))
    with pytest.raises(InolaError, match="custom_id"):
        client.batches.line("", "text")
    with pytest.raises(InolaError, match="at least one line"):
        await _call(client.files.create([]))
    with pytest.raises(InolaError, match="list of mappings"):
        await _call(client.files.create({"custom_id": "a"}))  # pyrefly: ignore[bad-assignment]
    with pytest.raises(InolaError, match="limit"):
        await _call(client.batches.list(limit=0))
    with pytest.raises(InolaError, match="Batch id"):
        await _call(client.batches.retrieve(""))


async def test_batch_lifecycle(clients: ClientFactory) -> None:
    seen: list[tuple[str, str, bytes]] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append((request.method, str(request.url), request.content))
        path = request.url.path
        if path.endswith("/content"):
            row = OUTPUT if "file_out" in path else FAILED
            return httpx2.Response(200, content=json.dumps(row).encode() + b"\n", headers={"x-expires-at": "99"})
        if path == "/v1/batches" and request.method == "GET":
            return httpx2.Response(200, json={"object": "list", "data": [BATCH], "first_id": "batch_1", "last_id": "batch_1", "has_more": False})
        if path == "/v1/files" and request.method == "GET":
            return httpx2.Response(200, json={"object": "list", "data": [FILE], "has_more": False})
        if request.method == "DELETE":
            return httpx2.Response(200, json={"id": "file_1", "object": "file", "deleted": True})
        if path.startswith("/v1/files/"):
            return httpx2.Response(200, json=FILE)
        return httpx2.Response(200, json=BATCH)

    client = clients(handler)
    batch = await _call(client.batches.create("file_1", metadata={"source": "test"}))
    assert seen[-1][:2] == ("POST", "https://api.inola.ai/v1/batches")
    assert json.loads(seen[-1][2]) == {"input_file_id": "file_1", "completion_window": "24h", "metadata": {"source": "test"}}
    assert batch.done and batch.request_counts.failed == 1 and batch.usage.tokens == 16 and batch.metadata == {"source": "test"}

    listed = await _call(client.batches.list(limit=10, after="batch_0"))
    assert seen[-1][1] == "https://api.inola.ai/v1/batches?limit=10&after=batch_0"
    assert [b.id for b in listed.data] == ["batch_1"] and listed.last_id == "batch_1"

    await _call(client.batches.retrieve("batch_1"))
    assert seen[-1][:2] == ("GET", "https://api.inola.ai/v1/batches/batch_1")
    await _call(client.batches.cancel("batch_1"))
    assert seen[-1][:2] == ("POST", "https://api.inola.ai/v1/batches/batch_1/cancel")

    results = await _call(client.batches.results("batch_1"))
    assert [r.custom_id for r in results] == ["doc-1", "doc-2"]
    assert results[0].status_code == 200 and results[0].response is not None
    assert results[0].response.nouls["billing"].noul == 0.9 and results[0].response.version == "1.4.0"
    assert results[1].response is None and results[1].error is not None and results[1].error.code == "too_long"

    content = await _call(client.files.content("file_out"))
    assert content.expires_at == 99 and content.results()[0].custom_id == "doc-1"
    assert (await _call(client.files.retrieve("file_1"))).filename == "in.jsonl"
    assert [f.id for f in (await _call(client.files.list())).data] == ["file_1"]
    assert (await _call(client.files.delete("file_1"))).deleted
    assert seen[-1][:2] == ("DELETE", "https://api.inola.ai/v1/files/file_1")


async def test_results_skip_missing_files(clients: ClientFactory) -> None:
    client = clients(lambda request: pytest.fail("nothing to download"))
    from inola_sdk import Batch

    batch = Batch(id="b", status="in_progress", input_file_id="f")
    assert await _call(client.batches.results(batch)) == []
    assert not batch.done
