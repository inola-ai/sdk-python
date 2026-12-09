"""Request builders for files and batches."""

import os
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any, TypeAlias
from urllib.parse import quote, urlencode

import httpx2

from inola_sdk._core.batch_types import BatchList, BatchResponse, FileContent, FileDeleted, FileList, FileResponse
from inola_sdk._core.config import Config
from inola_sdk._core.constants import BATCHES_PATH, CONTENT_TYPE_HEADER, FILES_PATH
from inola_sdk._core.content_types import Content
from inola_sdk._core.endpoints import _infer_body
from inola_sdk._core.errors import InolaError
from inola_sdk._core.json import deserialize, serialize
from inola_sdk._core.multipart import Part, encode_multipart
from inola_sdk._core.question_types import Question, QuestionsLike
from inola_sdk._core.transport import Request, prepare

FileInput: TypeAlias = "str | os.PathLike[str] | bytes | Iterable[Mapping[str, Any]]"
"""A batch input file: a path to a JSONL file, its bytes, or its lines as mappings (see `batches.line`)."""

Timeout: TypeAlias = "float | httpx2.Timeout | None"
Headers: TypeAlias = "Mapping[str, str] | None"


def batch_line(
    config: Config,
    custom_id: str,
    state: Content,
    questions: QuestionsLike | None,
    model: str | None,
    version: str | None,
    threshold: float | None,
) -> dict[str, Any]:
    if not isinstance(custom_id, str) or not custom_id:
        raise InolaError("custom_id is required and must be a nonempty string.")
    body = _infer_body(config, model, state, questions, version, threshold)
    # Plain JSON values, so the line can be inspected, stored or edited before upload.
    return {"custom_id": custom_id, "url": "/v1/infer", "body": deserialize(serialize(body))}


def batch_lines(
    config: Config,
    documents: "Mapping[str, Content] | Sequence[Content]",
    questions: QuestionsLike | None,
    model: str | None,
    version: str | None,
    threshold: float | None,
) -> list[dict[str, Any]]:
    # A mapping names the documents; a sequence is numbered from 0. A bare string is one document, not a sequence of characters.
    if isinstance(documents, (str, bytes, bytearray)) or not isinstance(documents, (Mapping, Sequence)):
        raise InolaError("documents must be a mapping of ids to documents or a sequence of documents.")
    items = list(documents.items()) if isinstance(documents, Mapping) else [(str(i), doc) for i, doc in enumerate(documents)]
    if not items:
        raise InolaError("At least one document is required.")
    return [batch_line(config, custom_id, doc, questions, model, version, threshold) for custom_id, doc in items]


def _file_bytes(file: Any) -> tuple[bytes, str]:
    if isinstance(file, (bytes, bytearray, memoryview)):
        return bytes(file), "batch_input.jsonl"
    if isinstance(file, (str, os.PathLike)):
        path = Path(file)
        return path.read_bytes(), path.name
    if isinstance(file, Mapping):
        raise InolaError("Pass the lines as a list of mappings, not one mapping.")
    lines = [serialize(line) for line in file]
    if not lines:
        raise InolaError("A batch input file needs at least one line.")
    return b"\n".join(lines) + b"\n", "batch_input.jsonl"


def prepare_upload(config: Config, file: Any, purpose: str, filename: str | None, timeout: Timeout, headers: Headers) -> Request[FileResponse]:
    content, default_name = _file_bytes(file)
    name = filename or default_name
    if not name.isascii() or '"' in name or "\r" in name or "\n" in name:
        raise InolaError("filename must be ASCII without quotes or line breaks.")
    request = prepare(config, "POST", FILES_PATH, None, timeout, headers, FileResponse)
    # The API reads `purpose` before `file`.
    content_type, body = encode_multipart(
        [Part("purpose", "text/plain", purpose.encode()), Part("file", "application/octet-stream", content, name)]
    )
    request.headers[CONTENT_TYPE_HEADER] = content_type
    return Request(request.method, request.url, request.headers, body, request.timeout, request.response_type, None)


def _id(value: str, what: str) -> str:
    if not isinstance(value, str) or not value:
        raise InolaError(f"{what} is required.")
    return quote(value, safe="")


def prepare_files(config: Config, timeout: Timeout, headers: Headers) -> Request[FileList]:
    return prepare(config, "GET", FILES_PATH, None, timeout, headers, FileList)


def prepare_file(config: Config, file_id: str, timeout: Timeout, headers: Headers) -> Request[FileResponse]:
    return prepare(config, "GET", f"{FILES_PATH}/{_id(file_id, 'File id')}", None, timeout, headers, FileResponse)


def prepare_file_delete(config: Config, file_id: str, timeout: Timeout, headers: Headers) -> Request[FileDeleted]:
    return prepare(config, "DELETE", f"{FILES_PATH}/{_id(file_id, 'File id')}", None, timeout, headers, FileDeleted)


def prepare_file_content(config: Config, file_id: str, timeout: Timeout, headers: Headers) -> Request[FileContent]:
    return prepare(config, "GET", f"{FILES_PATH}/{_id(file_id, 'File id')}/content", None, timeout, headers, FileContent)


def prepare_batch_create(
    config: Config, input_file_id: str, metadata: Mapping[str, Any] | None, timeout: Timeout, headers: Headers
) -> Request[BatchResponse]:
    _id(input_file_id, "input_file_id")
    body: dict[str, Any] = {"input_file_id": input_file_id, "completion_window": "24h"}
    if metadata is not None:
        body["metadata"] = dict(metadata)
    return prepare(config, "POST", BATCHES_PATH, body, timeout, headers, BatchResponse)


def prepare_batches(config: Config, limit: int | None, after: str | None, timeout: Timeout, headers: Headers) -> Request[BatchList]:
    query: dict[str, Any] = {}
    if limit is not None:
        if not isinstance(limit, int) or not 1 <= limit <= 100:
            raise InolaError("limit must be an integer from 1 to 100.")
        query["limit"] = limit
    if after is not None:
        query["after"] = after
    path = BATCHES_PATH + (f"?{urlencode(query)}" if query else "")
    return prepare(config, "GET", path, None, timeout, headers, BatchList)


def prepare_batch(config: Config, batch_id: str, timeout: Timeout, headers: Headers) -> Request[BatchResponse]:
    return prepare(config, "GET", f"{BATCHES_PATH}/{_id(batch_id, 'Batch id')}", None, timeout, headers, BatchResponse)


def prepare_batch_cancel(config: Config, batch_id: str, timeout: Timeout, headers: Headers) -> Request[BatchResponse]:
    return prepare(config, "POST", f"{BATCHES_PATH}/{_id(batch_id, 'Batch id')}/cancel", None, timeout, headers, BatchResponse)
