"""Model resource for the asynchronous client, exposed as `AsyncInolaClient.models`."""

from collections.abc import Mapping

import httpx2
from tenacity import AsyncRetrying

from inola_sdk._core.config import Config
from inola_sdk._core.endpoints import prepare_model, prepare_models
from inola_sdk._core.response_types import ListModelsResponse, ModelResponse
from inola_sdk._core.retry import RetryPolicy
from inola_sdk._core.transport import send_async


class AsyncModels:
    """Access to the models available to the account, reached through `AsyncInolaClient.models`."""

    def __init__(self, config: Config, http_client: httpx2.AsyncClient, retry: AsyncRetrying) -> None:
        self._config = config
        self._http_client = http_client
        self._retry = retry

    async def list(
        self,
        *,
        retry: RetryPolicy | None = None,
        timeout: float | httpx2.Timeout | None = None,
        extra_headers: Mapping[str, str] | None = None,
    ) -> ListModelsResponse:
        """List the models available to the account.

        Args:
            retry: An optional retry policy to override the client-level value for this call only.
            timeout: Per-operation timeout override; `None` inherits the client setting.
            extra_headers: Overrides for additional request headers; authentication, SDK identification,
                and `Accept` remain protected.

        Returns:
            A `ListModelsResponse` whose `models` holds each model's name, default version and availability.

        Raises:
            InolaAPIError: The server returns an unsuccessful HTTP response after any retries.
            InolaAPIConnectionError: The request cannot connect or times out after any retries.

        Examples:
            ```python
            from inola_sdk import AsyncInolaClient


            async def main() -> None:
                async with AsyncInolaClient() as client:
                    models = await client.models.list()
            ```
        """
        return await send_async(self._http_client, self._retry, prepare_models(self._config, timeout, extra_headers), retry)

    async def retrieve(
        self,
        model_id: str,
        *,
        retry: RetryPolicy | None = None,
        timeout: float | httpx2.Timeout | None = None,
        extra_headers: Mapping[str, str] | None = None,
    ) -> ModelResponse:
        """Get one model: `GET /v1/models/{id}`.

        Raises:
            InolaNotFoundError: The model is not available to the account.
        """
        request = prepare_model(self._config, model_id, timeout, extra_headers)
        return await send_async(self._http_client, self._retry, request, retry)
