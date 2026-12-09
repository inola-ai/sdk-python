"""File resource for the asynchronous client, exposed as `AsyncInolaClient.files`."""

from collections.abc import Mapping

import httpx2
from tenacity import AsyncRetrying

from inola_sdk._core.batch_endpoints import FileInput, prepare_file, prepare_file_content, prepare_file_delete, prepare_files, prepare_upload
from inola_sdk._core.batch_types import FileContent, FileDeleted, FileList, FileResponse
from inola_sdk._core.config import Config
from inola_sdk._core.retry import RetryPolicy
from inola_sdk._core.transport import send_async


class AsyncFiles:
    """Batch input files and batch results, reached through `AsyncInolaClient.files`."""

    def __init__(self, config: Config, http_client: httpx2.AsyncClient, retry: AsyncRetrying) -> None:
        self._config = config
        self._http_client = http_client
        self._retry = retry

    async def create(
        self,
        file: FileInput,
        *,
        purpose: str = "batch",
        filename: str | None = None,
        retry: RetryPolicy | None = None,
        timeout: float | httpx2.Timeout | None = None,
        extra_headers: Mapping[str, str] | None = None,
    ) -> FileResponse:
        """Upload a batch input file: `POST /v1/files`.

        Args:
            file: A path to a JSONL file, its bytes, or its lines as mappings, such as those `batches.line` builds.
                Up to 50 000 lines and 256 MB; all lines name one model and version, and each `custom_id` is unique.
            purpose: The use of the file; `batch`.
            filename: The name sent with the file; the path's name or `batch_input.jsonl` by default.
            retry: An optional retry policy to override the client-level value for this call only.
            timeout: Per-operation timeout override; `None` inherits the client setting.
            extra_headers: Overrides for additional request headers.

        Returns:
            The file; its `id` is the `input_file_id` of `batches.create`.
        """
        request = prepare_upload(self._config, file, purpose, filename, timeout, extra_headers)
        return await send_async(self._http_client, self._retry, request, retry)

    async def list(
        self,
        *,
        retry: RetryPolicy | None = None,
        timeout: float | httpx2.Timeout | None = None,
        extra_headers: Mapping[str, str] | None = None,
    ) -> FileList:
        """List the files of the organization: `GET /v1/files`."""
        return await send_async(self._http_client, self._retry, prepare_files(self._config, timeout, extra_headers), retry)

    async def retrieve(
        self,
        file_id: str,
        *,
        retry: RetryPolicy | None = None,
        timeout: float | httpx2.Timeout | None = None,
        extra_headers: Mapping[str, str] | None = None,
    ) -> FileResponse:
        """Get one file: `GET /v1/files/{id}`."""
        return await send_async(self._http_client, self._retry, prepare_file(self._config, file_id, timeout, extra_headers), retry)

    async def delete(
        self,
        file_id: str,
        *,
        retry: RetryPolicy | None = None,
        timeout: float | httpx2.Timeout | None = None,
        extra_headers: Mapping[str, str] | None = None,
    ) -> FileDeleted:
        """Delete a file at once: `DELETE /v1/files/{id}`."""
        return await send_async(self._http_client, self._retry, prepare_file_delete(self._config, file_id, timeout, extra_headers), retry)

    async def content(
        self,
        file_id: str,
        *,
        retry: RetryPolicy | None = None,
        timeout: float | httpx2.Timeout | None = None,
        extra_headers: Mapping[str, str] | None = None,
    ) -> FileContent:
        """Download a file: `GET /v1/files/{id}/content`.

        Returns:
            The bytes and expiry of the file; `results()` parses a batch result or error file.
        """
        return await send_async(self._http_client, self._retry, prepare_file_content(self._config, file_id, timeout, extra_headers), retry)
