"""Synchronous API client."""

from collections.abc import Mapping, Sequence
from contextlib import AbstractContextManager
from functools import cached_property
from types import TracebackType
from typing import Literal, overload

import httpx2
from typing_extensions import Self

from inola_sdk._core.assets import Asset, resolve_assets
from inola_sdk._core.attached import AttachedAssets
from inola_sdk._core.client.sync.batches import Batches
from inola_sdk._core.client.sync.files import Files
from inola_sdk._core.client.sync.models import Models
from inola_sdk._core.batch_types import BatchResponse
from inola_sdk._core.errors import InolaError
from inola_sdk._core.config import DEFAULT_LIMITS, Config
from inola_sdk._core.content_types import Content
from inola_sdk._core.endpoints import prepare_detect, prepare_infer, prepare_system_one, with_assets
from inola_sdk._core.json_types import JSONValue
from inola_sdk._core.question_types import Question, QuestionsLike
from inola_sdk._core.response_types import DetectResponse, InferResponse, SystemOneResponse
from inola_sdk._core.retry import RetryPolicy, build_tenacity
from inola_sdk._core.transport import Request, ResponseT, send


class InolaClient:
    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str | None = None,
        retry: RetryPolicy | None = None,
        timeout: float | httpx2.Timeout | None = None,
        headers: Mapping[str, str] | None = None,
        transport: httpx2.BaseTransport | None = None,
        http_client: httpx2.Client | None = None,
        base_url: str | None = None,
        compression: Literal["zstd", False] | None = None,
    ) -> None:
        """Create an HTTP client for [Inola API](https://inola.ai).

        Explicit options take precedence over environment variables; empty or whitespace-only
        environment values are ignored.

        !!! tip "Logging setup"
            The SDK logs to the `inola_sdk` logger; configure it through standard logging, or set
            `INOLA_LOG_LEVEL` (`debug`, `info`, ...) for a quick default. Secret headers are
            redacted from log output; request and response bodies are not.

        Args:
            api_key: Required API key; may be set via the `INOLA_API_KEY` environment variable.
                Leading and trailing whitespace is stripped. Empty keys, internal whitespace,
                control characters, and non-ASCII characters are rejected.
            model: Model used by calls that name none; may be set via the `INOLA_DEFAULT_MODEL` environment variable. There is no built-in default.
            retry: A `RetryPolicy` controlling retry behavior; see `RetryPolicy` for the available options and their
                defaults. Pass `RetryPolicy(max_retries=0)` to disable retries.
            timeout: Timeout for HTTP operations. Inherits `http_client.timeout` when supplied, otherwise the SDK default.
            headers: Additional request headers to set.
            transport: Optional custom HTTP transport, closed when this SDK client closes.
            http_client: Optional `httpx2.Client`; mutually exclusive with `transport`.
                Closed when this SDK client closes.
            base_url: API root; may be set via the `INOLA_BASE_URL` environment variable.
            compression: Request body compression: `"zstd"`, or `False`/`None` to send bodies uncompressed (the default,
                as the production API does not accept compressed bodies yet). zstd needs Python 3.14+ or the
                `inola-sdk[zstd]` extra.

        Raises:
            InolaError: The API key is missing or invalid, the timeout is invalid, or zstd compression is unavailable.
            ValueError: Both `transport` and `http_client` are supplied.

        Examples:
            ```python
            from inola_sdk import Choice, Noul, InolaClient

            with InolaClient() as client:
                result = client.system_one(
                    state="I was charged twice. Please help.",
                    questions={
                        "billing": Noul(instructions="Is this about billing?"),
                        "tone": Choice(
                            instructions="What is the tone?",
                            criteria={"calm": None, "angry": None},
                        ),
                    },
                )
                assert 0 <= result.nouls["billing"].noul <= 1
                assert result.choices["tone"].choice in {"calm", "angry"}
            ```
        """
        if transport is not None and http_client is not None:
            raise ValueError("transport and http_client are mutually exclusive.")
        if timeout is None and http_client is not None:
            timeout = http_client.timeout
        self._config = Config.resolve(api_key, base_url, model, timeout, headers, compression)
        self._retry = build_tenacity(retry)
        self._attached = AttachedAssets()
        self._http_client = (
            httpx2.Client(timeout=self._config.timeout, limits=DEFAULT_LIMITS, transport=transport) if http_client is None else http_client
        )

    @cached_property
    def models(self) -> Models:
        """An accessor for the Models API resource.

        Examples:
            ```python
            with InolaClient() as client:
                models = client.models.list()
            ```
        """
        return Models(self._config, self._http_client, self._retry)

    @cached_property
    def files(self) -> Files:
        """Batch input files and batch results: `/v1/files`."""
        return Files(self._config, self._http_client, self._retry)

    @cached_property
    def batches(self) -> Batches:
        """Batch mode: `/v1/batches`."""
        return Batches(self._config, self._http_client, self._retry)

    def attach_assets(self, assets: Asset | Sequence[Asset]) -> AbstractContextManager[None]:
        """Attach assets to calls made within a `with` block, for referencing them inside strings.

        Until the block exits, calls on this client send each attached asset whose reference, `str(asset)`, appears in the request.

        !!! warning
            The SDK only recognizes references to assets that are attached, passed in `assets`, or
            placed directly in the content. A reference to any other asset is sent as plain text,
            without the asset.

        Args:
            assets: An asset, or a sequence of them.

        Raises:
            InolaError: An attached value is not an asset.

        Examples:
            ```python
            from pathlib import Path

            from inola_sdk import Image, Noul, SystemOneResponse, InolaClient


            def inspect(client: InolaClient, path: Path) -> SystemOneResponse:
                photo = Image(path)
                with client.attach_assets(photo):
                    return client.system_one(
                        state=f"Product: {photo}",
                        questions={"damaged": Noul(instructions="Is the product damaged?")},
                    )
            ```
        """
        return self._attached.attach(assets)

    @overload
    def system_one(
        self,
        state: Content,
        questions: QuestionsLike,
        *,
        model: str | None = None,
        assets: Mapping[str, Asset] | None = None,
        retry: RetryPolicy | None = None,
        timeout: float | httpx2.Timeout | None = None,
        extra_headers: Mapping[str, str] | None = None,
        extra_body: Mapping[str, JSONValue | None] | None = None,
        response_model: None = None,
    ) -> SystemOneResponse: ...

    @overload
    def system_one(
        self,
        state: Content,
        questions: QuestionsLike,
        *,
        model: str | None = None,
        assets: Mapping[str, Asset] | None = None,
        retry: RetryPolicy | None = None,
        timeout: float | httpx2.Timeout | None = None,
        extra_headers: Mapping[str, str] | None = None,
        extra_body: Mapping[str, JSONValue | None] | None = None,
        response_model: type[ResponseT],
    ) -> ResponseT: ...

    def system_one(
        self,
        state: Content,
        questions: QuestionsLike,
        *,
        model: str | None = None,
        assets: Mapping[str, Asset] | None = None,
        retry: RetryPolicy | None = None,
        timeout: float | httpx2.Timeout | None = None,
        extra_headers: Mapping[str, str] | None = None,
        extra_body: Mapping[str, JSONValue | None] | None = None,
        response_model: type[ResponseT] | None = None,
    ) -> SystemOneResponse | ResponseT:
        """Answer named questions about text, structured state, or assets.

        See [System One](https://inola.ai/docs) for details.

        Args:
            state: Text, an asset, a JSON object, or an array to evaluate.
                See [state](https://inola.ai/docs) for details.
            questions: Nonempty mapping of names to question objects or raw dictionaries.
            model: Model override; `None` inherits the client default.
            assets: Assets keyed by the reference used for them in `state` or questions;
                see [Attaching media assets](../../usage/basic.md#attaching-media-assets).
            retry: An optional retry policy to override the client-level value for this call only.
            timeout: An optional timeout for http operations to override the client-level value for this call only, in seconds.
            extra_headers: Additional request headers to set.
            extra_body: Additional top-level request-body fields, shallow-merged over the body after
                `state`, `model`, `questions`, and `assets` are set. Merging is last-write-wins: a key that
                collides with those fields overrides it, and object values are
                replaced rather than deep-merged.
            response_model: Optional Pydantic `BaseModel` type describing the JSON response body,
                including any nested answer models.

        Returns:
            An instance of `response_model`, or `SystemOneResponse` with answers keyed by question
            name and model and token usage details when no custom model is supplied.

        Raises:
            InolaError: The request is invalid before it's sent, such as empty questions or an unreadable asset.
            InolaAPIError: The server returns an unsuccessful HTTP response after any retries.
            InolaAPIConnectionError: The request cannot connect or times out after any retries.
            InolaAPIResponseValidationError: The response body does not match the response model.

        Examples:
            Create questions with named arguments:

            ```python
            with InolaClient() as client:
                result = client.system_one(
                    state="I was charged twice. Please help.",
                    questions={
                        "billing": Noul(instructions="Is this about billing?"),
                        "tone": Choice(
                            instructions="What is the tone?",
                            criteria={"calm": None, "angry": None},
                        ),
                    },
                )
                assert 0 <= result.nouls["billing"].noul <= 1
                assert result.choices["tone"].choice in {"calm", "angry"}
            ```

            Pass questions as dictionaries:

            ```python
            with InolaClient() as client:
                result = client.system_one(
                    state={"message": "I was charged twice. Please help."},
                    questions={
                        "billing": {"type": "noul", "instructions": "Is this about billing?"},
                        "tone": {
                            "type": "choice",
                            "instructions": "What is the tone?",
                            "criteria": {"calm": None, "angry": None},
                        },
                    },
                )
                assert 0 <= result.nouls["billing"].noul <= 1
                assert result.choices["tone"].choice in {"calm", "angry"}
            ```
        """
        request, pending = prepare_system_one(
            self._config,
            state,
            questions,
            model,
            extra_body,
            timeout,
            extra_headers,
            SystemOneResponse if response_model is None else response_model,
            assets=assets,
            attached=self._attached.snapshot(),
        )
        if pending is not None:
            request = with_assets(request, resolve_assets(pending))
        return self._request(request, retry=retry)

    def infer(
        self,
        state: Content,
        questions: QuestionsLike | None = None,
        *,
        model: str | None = None,
        version: str | None = None,
        threshold: float | None = None,
        retry: RetryPolicy | None = None,
        timeout: float | httpx2.Timeout | None = None,
        extra_headers: Mapping[str, str] | None = None,
    ) -> InferResponse:
        """Run a model on one input: `POST /v1/infer`.

        Args:
            state: The text, JSON object or array the questions are about.
            questions: Named questions; for a detector, the kind of detection, such as
                `{"injection": Noul(instructions="ipi")}`. Optional for a detector.
            model: Model name; `None` inherits the client's model.
            version: Model version; the model's default version when `None`.
            threshold: Detector threshold from 0 to 1; the model's own point when `None`.
            retry: An optional retry policy to override the client-level value for this call only.
            timeout: Per-operation timeout override; `None` inherits the client setting.
            extra_headers: Additional request headers to set.

        Returns:
            An `InferResponse` with answers keyed by question name, the model version and usage.

        Raises:
            InolaError: The request is invalid before it's sent, such as no model or a threshold outside 0 to 1.
            InolaAPIError: The server returns an unsuccessful HTTP response after any retries.
            InolaAPIConnectionError: The request cannot connect or times out after any retries.
        """
        request = prepare_infer(
            self._config,
            model,
            state,
            questions,
            version,
            threshold,
            timeout,
            extra_headers,
        )
        return self._request(request, retry=retry)

    @overload
    def infer_many(
        self,
        states: Mapping[str, Content],
        questions: QuestionsLike | None = None,
        *,
        mode: Literal["online"] = "online",
        model: str | None = None,
        version: str | None = None,
        threshold: float | None = None,
        retry: RetryPolicy | None = None,
        timeout: float | httpx2.Timeout | None = None,
        extra_headers: Mapping[str, str] | None = None,
    ) -> dict[str, InferResponse]: ...
    @overload
    def infer_many(
        self,
        states: Sequence[Content],
        questions: QuestionsLike | None = None,
        *,
        mode: Literal["online"] = "online",
        model: str | None = None,
        version: str | None = None,
        threshold: float | None = None,
        retry: RetryPolicy | None = None,
        timeout: float | httpx2.Timeout | None = None,
        extra_headers: Mapping[str, str] | None = None,
    ) -> list[InferResponse]: ...
    @overload
    def infer_many(
        self,
        states: Mapping[str, Content] | Sequence[Content],
        questions: QuestionsLike | None = None,
        *,
        mode: Literal["batch"],
        model: str | None = None,
        version: str | None = None,
        threshold: float | None = None,
        retry: RetryPolicy | None = None,
        timeout: float | httpx2.Timeout | None = None,
        extra_headers: Mapping[str, str] | None = None,
    ) -> BatchResponse: ...
    def infer_many(
        self,
        states: Mapping[str, Content] | Sequence[Content],
        questions: QuestionsLike | None = None,
        *,
        mode: Literal["online", "batch"] = "online",
        model: str | None = None,
        version: str | None = None,
        threshold: float | None = None,
        retry: RetryPolicy | None = None,
        timeout: float | httpx2.Timeout | None = None,
        extra_headers: Mapping[str, str] | None = None,
    ) -> dict[str, InferResponse] | list[InferResponse] | BatchResponse:
        """Run one set of questions, such as a `Questionnaire`, on many inputs; the arguments are those of `infer`.

        Args:
            states: The inputs. A mapping names them by your id; a sequence is numbered from 0.
            mode: `"online"` calls `infer` for each input and returns the answers now, as a dict for a mapping and
                a list in input order for a sequence. `"batch"` uploads the inputs as a batch input file, creates the
                batch and returns it: poll `batches.retrieve` and read `batches.results`. The ids of its results are
                your mapping keys, or "0", "1" and so on.

        Raises:
            InolaError: The request is invalid before it's sent, such as no inputs.
            InolaAPIError: The server returns an unsuccessful HTTP response after any retries.
        """
        if mode not in ("online", "batch"):
            raise InolaError('mode must be "online" or "batch".')
        if isinstance(states, (str, bytes, bytearray)) or not isinstance(states, (Mapping, Sequence)):
            raise InolaError("states must be a mapping of ids to inputs or a sequence of inputs.")
        if not states:
            raise InolaError("At least one input is required.")
        if mode == "batch":
            lines = self.batches.lines(states, questions, model=model, version=version, threshold=threshold)
            file = self.files.create(lines, retry=retry, timeout=timeout, extra_headers=extra_headers)
            return self.batches.create(file.id, retry=retry, timeout=timeout, extra_headers=extra_headers)
        if isinstance(states, Mapping):
            return {key: self.infer(value, questions, model=model, version=version, threshold=threshold, retry=retry, timeout=timeout, extra_headers=extra_headers) for key, value in states.items()}
        return [self.infer(value, questions, model=model, version=version, threshold=threshold, retry=retry, timeout=timeout, extra_headers=extra_headers) for value in states]

    def detect(
        self,
        text: str,
        *,
        model: str,
        threshold: float | None = None,
        retry: RetryPolicy | None = None,
        timeout: float | httpx2.Timeout | None = None,
        extra_headers: Mapping[str, str] | None = None,
    ) -> DetectResponse:
        """Check a text for prompt injection: instructions hidden in a document that try to steer your AI system.

        A shortcut for `infer` with the detection question `ipi`.

        Args:
            text: The document to check. An empty text is sent, and the detector answers that it holds no injection.
            model: Detector model name; required.
            threshold: Probability above which the verdict is an injection, from 0 to 1; the model's own point when `None`.
            retry: An optional retry policy to override the client-level value for this call only.
            timeout: Per-operation timeout override; `None` inherits the client setting.
            extra_headers: Overrides for additional request headers; authentication and SDK identification stay protected.

        Returns:
            A `DetectResponse` with the verdict (`is_injection`) and the `score`.

        Raises:
            InolaError: The text is not a string or the threshold is outside 0 to 1.
            InolaAPIError: The server returns an unsuccessful HTTP response after any retries.
            InolaAPIConnectionError: The request cannot connect or times out after any retries.
        """
        request = prepare_detect(self._config, text, model, threshold, timeout, extra_headers)
        return self._request(request, retry=retry)

    def _request(self, request: Request[ResponseT], *, retry: RetryPolicy | None = None) -> ResponseT:
        return send(self._http_client, self._retry, request, retry)

    def close(self) -> None:
        """Release network resources and close the underlying HTTP client, including a supplied one."""
        self._http_client.close()

    def __enter__(self) -> Self:
        """Enter the client context."""
        return self

    def __exit__(self, exc_type: type[BaseException] | None, exc_value: BaseException | None, traceback: TracebackType | None) -> None:
        """Close the client context."""
        self.close()
