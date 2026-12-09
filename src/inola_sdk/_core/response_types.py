"""Ergonomic answer objects and response metadata, built on the generated wire schemas.

The System One answer wire models live in `inola_sdk._schemas.system_one`. The public answer types
subclass them, adding immutability and integer-keyed score maps. Because the answer models are tagged,
the public `Answer` union validates by discriminator; per-answer dispatch is kept only to skip answer
kinds a future API adds without failing the whole response.
"""

from functools import cached_property
from typing import Annotated, Any, Literal, TypeAlias

import httpx2
from pydantic import ConfigDict, Field, ValidationError, model_serializer
from pydantic.functional_serializers import SerializerFunctionWrapHandler
from typing_extensions import Self, override

from inola_sdk._core.json import deserialize, serialize
from inola_sdk._core.logging import logger
from inola_sdk._core.schemas.base import Response, Schema, _ResponseMixin, format_error_path, format_path, validation_error
from inola_sdk._schemas import system_one as wire


_UNSURE_EXTENSIONS = ("allow_unsure", "unsure", "probabilities_with_unsure")
_NOUL_EXTENSIONS = (*_UNSURE_EXTENSIONS, "threshold", "verdict", "verdicts")


def _omit_unset(data: dict[str, Any], keys: tuple[str, ...]) -> dict[str, Any]:
    """Drop optional extension fields the service did not send, so a plain answer serializes as before."""
    for key in keys:
        if data.get(key) is None:
            data.pop(key, None)
    return data


class NoulAnswer(wire.NoulAnswer):
    """A yes/no answer.

    See the [noul primitive](https://inola.ai/docs) for details.
    """

    model_config = ConfigDict(extra="ignore", frozen=True, strict=True)

    type: Literal["noul"] = "noul"  # pyrefly: ignore[bad-override]

    @model_serializer(mode="wrap")
    def _omit_unset_extensions(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        return _omit_unset(handler(self), _NOUL_EXTENSIONS)


class ChoiceAnswer(wire.ChoiceAnswer):
    """A selected label and its probabilities.

    See the [choice primitive](https://inola.ai/docs) for details.
    """

    model_config = ConfigDict(extra="ignore", frozen=True, strict=True)

    type: Literal["choice"] = "choice"  # pyrefly: ignore[bad-override]

    @model_serializer(mode="wrap")
    def _omit_unset_extensions(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        return _omit_unset(handler(self), _UNSURE_EXTENSIONS)


class ScoreAnswer(wire.ScoreAnswer):
    """An expected score with its rubric and probabilities.

    See the [score primitive](https://inola.ai/docs) for details.
    """

    model_config = ConfigDict(extra="ignore", frozen=True, strict=True)

    type: Literal["score"] = "score"  # pyrefly: ignore[bad-override]
    # JSON object keys are strings; `dict[int, ...]` tells Pydantic to coerce them to the integer score
    # levels. `Any` (not the recursive JSON value) keeps the nested values decodable.
    legend: dict[int, str | dict[str, Any] | list[Any]]  # pyrefly: ignore[bad-override]
    """Rubric descriptions keyed by integer score."""
    probabilities: dict[int, float]  # pyrefly: ignore[bad-override]
    """Probabilities keyed by integer score."""

    @model_serializer(mode="wrap")
    def _omit_unset_extensions(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        return _omit_unset(handler(self), _UNSURE_EXTENSIONS)


class BoxCoordinates(wire.BoxCoordinates):
    """A box's edges as fractions of the image's height (`top`, `bottom`) and width (`left`, `right`)."""

    model_config = ConfigDict(extra="ignore", frozen=True, strict=True)


class BoxAnswer(wire.BoxAnswer):
    """A located box with its confidence."""

    model_config = ConfigDict(extra="ignore", frozen=True, strict=True)

    type: Literal["box"] = "box"  # pyrefly: ignore[bad-override]
    box: BoxCoordinates  # pyrefly: ignore[bad-override]
    """The box's edges as fractions of the image's height and width, from 0 to 1."""
    confidence: float | None  # pyrefly: ignore[bad-override]
    """Confidence for the box, from 0 to 1, or `None` when the model does not provide it."""


Answer: TypeAlias = Annotated[NoulAnswer | ChoiceAnswer | ScoreAnswer | BoxAnswer, Field(discriminator="type")]
"""An answer to a single question, identified by its `type`."""


class Usage(wire.Usage):
    """Token counts for a request, when reported by the API."""

    model_config = ConfigDict(extra="ignore", frozen=True, strict=True)

    input_tokens: int | None = None  # pyrefly: ignore[bad-override]
    """Number of input tokens used, or `None` when the API did not report it."""
    output_tokens: int | None = None  # pyrefly: ignore[bad-override]
    """Number of output tokens used, or `None` when the API did not report it."""


_ANSWER_TYPES = {"noul", "choice", "score", "box"}


def _prepare_system_one_response(response: httpx2.Response, answer_fields: set[str], decoded: Any = None) -> dict[str, Any]:
    """Validate answers, drop future types, and lift declared answer fields into top-level keys."""
    if decoded is None:
        decoded = deserialize(response.content)
    if not isinstance(decoded, dict):
        raise validation_error(response, "")
    answers = decoded.get("answers")
    if isinstance(answers, dict):
        for name, raw in list(answers.items()):
            if not isinstance(raw, dict) or not isinstance(raw.get("type"), str):
                raise validation_error(response, f"answers.{name}.type")
            if raw["type"] not in _ANSWER_TYPES:
                # Forward-compat: ignore answer types this SDK version does not model. The raw payload
                # is still available through `response.raw_http_response`.
                logger.warning("Ignoring answer %r with unrecognized type %r", name, raw["type"])
                del answers[name]
        for answer_field in answer_fields & answers.keys():
            decoded[answer_field] = answers[answer_field]
    return decoded


class SystemOneResponse(Response):
    """Answers grouped by question type with model and usage metadata.

    See [System One](https://inola.ai/docs) for details.
    """

    model: str
    """The model used to answer the request."""
    usage: Usage
    """Token usage for the request."""
    answers: dict[str, Answer] = Field(default_factory=dict)
    """All answer objects keyed by question name."""

    @cached_property
    def nouls(self) -> dict[str, NoulAnswer]:
        """Yes/no answers keyed by question name."""
        return {name: answer for name, answer in self.answers.items() if isinstance(answer, NoulAnswer)}

    @cached_property
    def choices(self) -> dict[str, ChoiceAnswer]:
        """Choice answers keyed by question name."""
        return {name: answer for name, answer in self.answers.items() if isinstance(answer, ChoiceAnswer)}

    @cached_property
    def scores(self) -> dict[str, ScoreAnswer]:
        """Score answers keyed by question name."""
        return {name: answer for name, answer in self.answers.items() if isinstance(answer, ScoreAnswer)}

    @cached_property
    def boxes(self) -> dict[str, BoxAnswer]:
        """Box answers keyed by question name."""
        return {name: answer for name, answer in self.answers.items() if isinstance(answer, BoxAnswer)}

    @classmethod
    @override
    def _decode(cls, response: httpx2.Response) -> Self:
        answer_fields = set(cls.model_fields) - set(SystemOneResponse.model_fields)
        decoded = _prepare_system_one_response(response, answer_fields)
        try:
            return cls.model_validate_json(serialize(decoded))
        except ValidationError as error:
            location = list(error.errors(include_url=False)[0]["loc"])
            match location:
                case ["answers", _, answer_type, *_] if answer_type in _ANSWER_TYPES:
                    del location[2]
            raise validation_error(response, format_path(location)) from error


class InferUsage(Usage):
    """Token counts and latency of an `infer` call."""

    tokens: int | None = None
    """Billable tokens."""
    latency_ms: int | None = None
    """Time the service spent on the request, in milliseconds."""


class InferResponse(SystemOneResponse):
    """The result of `infer`: answers keyed by question name, with the model version that gave them."""

    id: str | None = None
    """Request id."""
    version: str | None = None
    """The model version that answered."""
    output_schema_id: str | None = None
    """The schema of the output, such as `decision.v1`."""
    created_at: str | None = None
    """When the response was made, as an ISO 8601 time."""
    usage: InferUsage = Field(default_factory=InferUsage)
    """Token usage and latency for the request."""

    @classmethod
    @override
    def _decode(cls, response: httpx2.Response) -> Self:
        decoded = deserialize(response.content)
        if not isinstance(decoded, dict):
            raise validation_error(response, "")
        output = decoded.pop("output", None)
        if isinstance(output, dict) and "answers" in output:
            decoded["answers"] = output["answers"]
        answer_fields = set(cls.model_fields) - set(InferResponse.model_fields)
        decoded = _prepare_system_one_response(response, answer_fields, decoded)
        try:
            return cls.model_validate_json(serialize(decoded))
        except ValidationError as error:
            location = list(error.errors(include_url=False)[0]["loc"])
            match location:
                case ["answers", _, answer_type, *_] if answer_type in _ANSWER_TYPES:
                    del location[2]
            raise validation_error(response, format_path(location)) from error


DETECT_QUESTION = "injection"
"""The question name `detect` asks the detector under."""


class DetectResponse(Response):
    """The detector's verdict for one text."""

    model: str
    """The model and version that answered, such as `cordon-mini-2.2.2`."""
    is_injection: bool
    """The verdict at `threshold`."""
    score: float
    """Probability that the text contains an injection, from 0 to 1."""
    id: str | None = None
    """Request id of the response."""
    threshold: float | None = None
    """The threshold the verdict was made at."""
    verdicts: dict[str, bool] = Field(default_factory=dict)
    """Verdicts at fixed false-positive rates, such as `fpr_1e-03`."""
    n_tokens: int | None = None
    """Length of the text in tokens, the basis of billing."""
    latency_ms: float | None = None
    """Time the service spent on the request, in milliseconds."""

    @classmethod
    @override
    def _decode(cls, response: httpx2.Response) -> Self:
        decoded = deserialize(response.content)
        if not isinstance(decoded, dict):
            raise validation_error(response, "")
        answers = (decoded.get("output") or {}).get("answers") if isinstance(decoded.get("output"), dict) else None
        if not isinstance(answers, dict) or not isinstance(answers.get(DETECT_QUESTION), dict):
            raise validation_error(response, f"output.answers.{DETECT_QUESTION}")
        answer = answers[DETECT_QUESTION]
        usage = decoded.get("usage") if isinstance(decoded.get("usage"), dict) else {}
        model, version = decoded.get("model"), decoded.get("version")
        flat = {
            "model": f"{model}-{version}" if model and version else model,
            "is_injection": answer.get("verdict"),
            "score": answer.get("noul"),
            "id": decoded.get("id"),
            "threshold": answer.get("threshold"),
            "verdicts": answer.get("verdicts") or {},
            "n_tokens": usage.get("input_tokens"),
            "latency_ms": usage.get("latency_ms"),
        }
        try:
            return cls.model_validate_json(serialize(flat))
        except ValidationError as error:
            raise validation_error(
                response,
                format_error_path(("output", "answers", DETECT_QUESTION), error),
            ) from error


class ModelMetadata(Schema):
    """A model available to the account."""

    name: str
    """Model name accepted by a request's model field."""
    id: str | None = None
    """Model id; the same as `name` for current models."""
    description: str | None = None
    """What the model does."""
    release_date: str | None = None
    """Release date of the default version, formatted as YYYY-MM-DD."""
    default_version: str | None = None
    """The version a request gets when it names no version."""
    availability: str | None = None
    """Whether the model answers now: `online`, `batch` or `none`."""

    @model_serializer(mode="wrap")
    def _omit_unset_fields(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        return _omit_unset(handler(self), ("id", "description", "release_date", "default_version", "availability"))


class ModelResponse(ModelMetadata, _ResponseMixin):
    """One model, as `models.retrieve` returns it."""

    @classmethod
    @override
    def _decode(cls, response: httpx2.Response) -> Self:
        try:
            return cls.model_validate_json(response.content)
        except ValidationError as error:
            raise validation_error(response, format_error_path((), error)) from error


class ListModelsResponse(Response):
    """The models available to the account."""

    models: tuple[ModelMetadata, ...]
    """The available models."""

    @classmethod
    @override
    def _decode(cls, response: httpx2.Response) -> Self:
        decoded = deserialize(response.content)
        # `data` is the list; older responses carried it as `models` only.
        if isinstance(decoded, dict) and isinstance(decoded.get("data"), list):
            decoded = {"models": decoded["data"]}
        try:
            return cls.model_validate_json(serialize(decoded))
        except ValidationError as error:
            raise validation_error(response, format_error_path((), error)) from error
