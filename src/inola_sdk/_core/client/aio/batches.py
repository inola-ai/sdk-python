"""Batch resource for the asynchronous client, exposed as `AsyncInolaClient.batches`."""

import builtins
from collections.abc import Mapping, Sequence
from typing import Any

import httpx2
from tenacity import AsyncRetrying

from inola_sdk._core.batch_endpoints import batch_line, batch_lines, batch_lines, prepare_batch, prepare_batch_cancel, prepare_batch_create, prepare_batches, prepare_file_content
from inola_sdk._core.batch_types import Batch, BatchList, BatchResponse, BatchResult
from inola_sdk._core.config import Config
from inola_sdk._core.content_types import Content
from inola_sdk._core.question_types import Question, QuestionsLike
from inola_sdk._core.retry import RetryPolicy
from inola_sdk._core.transport import send_async


class AsyncBatches:
    """Batch mode: many `infer` requests answered within 24 hours, reached through `AsyncInolaClient.batches`.

    Examples:
        ```python
        from inola_sdk import AsyncInolaClient, Noul

        async with AsyncInolaClient() as client:
            question = {"billing": Noul(instructions="Is this about billing?")}
            lines = [client.batches.line(str(i), text, question, model="decider-mini") for i, text in enumerate(texts)]
            batch = await client.batches.create((await client.files.create(lines)).id)
            # later
            batch = await client.batches.retrieve(batch.id)
            if batch.done:
                for result in await client.batches.results(batch):
                    print(result.custom_id, result.response.nouls["billing"].noul if result.response else result.error)
        ```
    """

    def __init__(self, config: Config, http_client: httpx2.AsyncClient, retry: AsyncRetrying) -> None:
        self._config = config
        self._http_client = http_client
        self._retry = retry

    def line(
        self,
        custom_id: str,
        state: Content,
        questions: QuestionsLike | None = None,
        *,
        model: str | None = None,
        version: str | None = None,
        threshold: float | None = None,
    ) -> dict[str, Any]:
        """Build one line of a batch input file: the body `infer` would send, under your `custom_id`.

        Nothing is sent. The arguments are those of `infer`; `model` falls back to the client's model.
        """
        return batch_line(self._config, custom_id, state, questions, model, version, threshold)

    def lines(
        self,
        documents: Mapping[str, Content] | Sequence[Content],
        questions: QuestionsLike | None = None,
        *,
        model: str | None = None,
        version: str | None = None,
        threshold: float | None = None,
    ) -> builtins.list[dict[str, Any]]:
        """Build the lines of a batch input file: one questionnaire applied to many documents.

        Nothing is sent. The arguments are those of `infer`, with many documents: `questions` is a `Questionnaire`,
        a mapping of questions or a lone question. `documents` is a mapping of your `custom_id` to the document, or a
        sequence, whose items get the ids "0", "1", and so on. The result goes to `files.create`.
        """
        return batch_lines(self._config, documents, questions, model, version, threshold)

    async def create(
        self,
        input_file_id: str,
        *,
        metadata: Mapping[str, Any] | None = None,
        retry: RetryPolicy | None = None,
        timeout: float | httpx2.Timeout | None = None,
        extra_headers: Mapping[str, str] | None = None,
    ) -> BatchResponse:
        """Create a batch from an uploaded file: `POST /v1/batches`.

        A request that times out may still have created the batch; check `list()` before creating it again.

        Args:
            input_file_id: The `id` of a file uploaded with `files.create`.
            metadata: Your data, returned in the batch object.
        """
        request = prepare_batch_create(self._config, input_file_id, metadata, timeout, extra_headers)
        return await send_async(self._http_client, self._retry, request, retry)

    async def list(
        self,
        *,
        limit: int | None = None,
        after: str | None = None,
        retry: RetryPolicy | None = None,
        timeout: float | httpx2.Timeout | None = None,
        extra_headers: Mapping[str, str] | None = None,
    ) -> BatchList:
        """List the batches of the organization: `GET /v1/batches`.

        Args:
            limit: How many batches to return, 1 to 100.
            after: Return the batches after this batch id, such as the previous page's `last_id`.
        """
        request = prepare_batches(self._config, limit, after, timeout, extra_headers)
        return await send_async(self._http_client, self._retry, request, retry)

    async def retrieve(
        self,
        batch_id: str,
        *,
        retry: RetryPolicy | None = None,
        timeout: float | httpx2.Timeout | None = None,
        extra_headers: Mapping[str, str] | None = None,
    ) -> BatchResponse:
        """Get one batch: `GET /v1/batches/{id}`."""
        return await send_async(self._http_client, self._retry, prepare_batch(self._config, batch_id, timeout, extra_headers), retry)

    async def cancel(
        self,
        batch_id: str,
        *,
        retry: RetryPolicy | None = None,
        timeout: float | httpx2.Timeout | None = None,
        extra_headers: Mapping[str, str] | None = None,
    ) -> BatchResponse:
        """Cancel a batch: `POST /v1/batches/{id}/cancel`.

        A batch whose processing has not started is cancelled at once. A running batch is cancelled no sooner than
        15 minutes after its creation: until then it shows `status="cancelling"` with `cancel_at`. Items answered
        until then are billed.
        """
        return await send_async(self._http_client, self._retry, prepare_batch_cancel(self._config, batch_id, timeout, extra_headers), retry)

    async def results(
        self,
        batch: Batch | str,
        *,
        retry: RetryPolicy | None = None,
        timeout: float | httpx2.Timeout | None = None,
        extra_headers: Mapping[str, str] | None = None,
    ) -> builtins.list[BatchResult]:
        """Download the answered and the failed items of a batch, so far.

        Args:
            batch: A batch, or its id to retrieve it first.

        Returns:
            One `BatchResult` per item: `response` holds the `infer` response, or `error` why the item failed.
        """
        if isinstance(batch, str):
            batch = await self.retrieve(batch, retry=retry, timeout=timeout, extra_headers=extra_headers)
        results: builtins.list[BatchResult] = []
        for file_id in (batch.output_file_id, batch.error_file_id):
            if file_id:
                request = prepare_file_content(self._config, file_id, timeout, extra_headers)
                results += (await send_async(self._http_client, self._retry, request, retry)).results()
        return results
