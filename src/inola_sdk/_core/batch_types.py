"""Files and batches: `/v1/files` and `/v1/batches`, the API's batch mode."""

from typing import Any

import httpx2
from pydantic import Field, ValidationError
from typing_extensions import Self, override

from inola_sdk._core.json import deserialize, serialize
from inola_sdk._core.response_types import InferResponse
from inola_sdk._core.schemas.base import Schema, _ResponseMixin, format_error_path, validation_error


class _JSONResponse(Schema, _ResponseMixin):
    @classmethod
    @override
    def _decode(cls, response: httpx2.Response) -> Self:
        try:
            return cls.model_validate_json(response.content)
        except ValidationError as error:
            raise validation_error(response, format_error_path((), error)) from error


class FileObject(Schema):
    """An uploaded batch input file, or a batch's result or error file."""

    id: str
    """The file id; an input file's id is the `input_file_id` of a batch."""
    bytes: int | None = None
    """The size of the file."""
    created_at: int | None = None
    """Unix time of the upload."""
    filename: str | None = None
    purpose: str | None = None
    """`batch` for an input file; result files may carry another purpose."""
    status: str | None = None
    expires_at: int | None = None
    """Unix time when the file is deleted."""


class FileResponse(FileObject, _JSONResponse):
    """One file, as `files.create` and `files.retrieve` return it."""


class FileList(_JSONResponse):
    """The files of the organization."""

    data: tuple[FileObject, ...]
    has_more: bool = False


class FileDeleted(_JSONResponse):
    """The result of `files.delete`."""

    id: str
    deleted: bool


class BatchItemError(Schema):
    """Why one item of a batch failed."""

    code: str
    """`invalid_request`, `too_long`, `item_failed` or `service_refused`."""
    message: str
    param: str | None = None


class BatchResult(Schema):
    """One line of a batch result or error file."""

    id: str
    """The item id: the batch id and the item number."""
    custom_id: str
    """The `custom_id` of the input line."""
    status_code: int | None = None
    """The HTTP status the item would have had as a real-time request."""
    response: InferResponse | None = None
    """The `infer` response for the line; `None` when the item failed."""
    error: BatchItemError | None = None


def parse_results(content: bytes, source: httpx2.Response | None = None) -> list[BatchResult]:
    """Parse the JSONL of a batch result or error file, one `BatchResult` per line."""
    results = []
    for number, line in enumerate(content.splitlines()):
        if not line.strip():
            continue
        item = deserialize(line)
        if not isinstance(item, dict):
            raise _line_error(source, number, "")
        wrapped = item.get("response")
        response = None
        status_code = None
        if isinstance(wrapped, dict):
            status_code = wrapped.get("status_code")
            body = wrapped.get("body")
            if isinstance(body, dict):
                # Each body is an `infer` response, decoded the same way as one sent in real time.
                response = InferResponse._decode(httpx2.Response(status_code or 200, content=serialize(body)))  # noqa: SLF001
        try:
            fields = {"id": item.get("id"), "custom_id": item.get("custom_id"), "status_code": status_code, "error": item.get("error")}
            results.append(BatchResult.model_validate({**fields, "response": response}))
        except ValidationError as error:
            raise _line_error(source, number, format_error_path((), error)) from error
    return results


def _line_error(source: httpx2.Response | None, number: int, path: str) -> Exception:
    if source is None:
        return ValueError(f"Line {number + 1} is not a batch result{': ' + path if path else ''}.")
    return validation_error(source, f"[{number}]{'.' + path if path else ''}")


class FileContent(Schema, _ResponseMixin):
    """The bytes of a file, as `files.content` returns them."""

    content: bytes
    """The file, JSONL for batch files."""
    expires_at: int | None = None
    """Unix time when the file is deleted, from the `X-Expires-At` header."""

    @classmethod
    @override
    def _decode(cls, response: httpx2.Response) -> Self:
        expires = response.headers.get("x-expires-at")
        return cls(content=response.content, expires_at=int(expires) if expires and expires.isdigit() else None)

    def results(self) -> list[BatchResult]:
        """Parse the file as batch results, one `BatchResult` per line."""
        raw: httpx2.Response | None = self.__dict__.get("_raw")
        return parse_results(self.content, raw)


class BatchRequestCounts(Schema):
    total: int = 0
    completed: int = 0
    failed: int = 0


class BatchUsage(Schema):
    tokens: int | None = None
    """Tokens billed so far."""
    input_tokens: int | None = None
    output_tokens: int | None = None


class Batch(Schema):
    """A batch: its status, counts and files."""

    id: str
    status: str
    """`validating`, `in_progress`, `finalizing`, `completed`, `failed`, `cancelling` or `cancelled`."""
    input_file_id: str
    output_file_id: str | None = None
    """The results; appears with the first result."""
    error_file_id: str | None = None
    """The failed items."""
    endpoint: str | None = None
    request_counts: BatchRequestCounts = Field(default_factory=BatchRequestCounts)
    usage: BatchUsage = Field(default_factory=BatchUsage)
    completion_window: str | None = None
    metadata: dict[str, Any] | None = None
    created_at: int | None = None
    in_progress_at: int | None = None
    started_at: int | None = None
    completed_at: int | None = None
    estimated_completion_at: int | None = None
    """When the batch is expected to be done; updated as it runs."""
    expires_at: int | None = None
    """When the results are deleted."""
    cancel_at: int | None = None
    """On a deferred cancellation, when the batch is cancelled."""
    cancel_in_s: int | None = None
    cancel_note: str | None = None

    @property
    def done(self) -> bool:
        """Whether the batch has stopped: completed, failed or cancelled."""
        return self.status in {"completed", "failed", "cancelled", "expired"}


class BatchResponse(Batch, _JSONResponse):
    """One batch, as `batches.create`, `retrieve` and `cancel` return it."""


class BatchList(_JSONResponse):
    """The batches of the organization, newest first."""

    data: tuple[Batch, ...]
    first_id: str | None = None
    last_id: str | None = None
    has_more: bool = False
