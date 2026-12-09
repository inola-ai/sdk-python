"""Question objects and raw input models."""

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any, Literal, TypeAlias, overload

from pydantic import BaseModel, ConfigDict, Field, model_serializer
from pydantic.functional_serializers import SerializerFunctionWrapHandler
from typing_extensions import NotRequired, TypedDict

from inola_sdk._core.content_types import Content
from inola_sdk._schemas import api
from inola_sdk._schemas import system_one as wire


class NoulCriteria(TypedDict, total=False, closed=True):
    """Optional descriptions of the yes and no outcomes.

    See the [noul primitive](https://inola.ai/docs) for details.
    """

    true: Content | None
    """Description of the yes outcome as text, an asset, a JSON object, or an array; `None` leaves it undescribed."""
    false: Content | None
    """Description of the no outcome as text, an asset, a JSON object, or an array; `None` leaves it undescribed."""


class _DescribedTrue(TypedDict, closed=True):
    true: Content
    false: NotRequired[Content | None]


class _DescribedFalse(TypedDict, closed=True):
    true: NotRequired[Content | None]
    false: Content


class NoulModel(TypedDict, closed=True):
    """A yes/no question dictionary with `type="noul"`.

    See the [noul primitive](https://inola.ai/docs) for details.
    """

    type: Literal["noul"]
    instructions: NotRequired[Content | None]
    """The question to ask, expressed as text, an asset, a JSON object, or an array; optional when `criteria` describes an outcome."""
    criteria: NotRequired[NoulCriteria | None]
    """Optional descriptions of the yes and no outcomes; required when `instructions` is `None`."""
    allow_unsure: NotRequired[bool]
    """Also return `unsure` and `probabilities_with_unsure`; the `noul` value is unchanged. Off unless set."""


class ChoiceModel(TypedDict, closed=True):
    """A choice question dictionary with `type="choice"`.

    See the [choice primitive](https://inola.ai/docs) for details.
    """

    type: Literal["choice"]
    instructions: NotRequired[Content | None]
    """The question to ask, expressed as text, an asset, a JSON object, or an array; optional."""
    criteria: Mapping[str, Content | None]
    """A nonempty mapping of labels to text, asset, object, or array descriptions, or `None` for undescribed labels."""
    allow_unsure: NotRequired[bool]
    """Also return `unsure` and `probabilities_with_unsure`; the main fields keep their meaning. Off unless set."""


class ScoreModel(TypedDict, closed=True):
    """A score question dictionary with `type="score"`.

    See the [score primitive](https://inola.ai/docs) for details.
    """

    type: Literal["score"]
    instructions: NotRequired[Content | None]
    """The question to ask, expressed as text, an asset, a JSON object, or an array; optional."""
    criteria: Sequence[Content]
    """A nonempty, ordered list of text, asset, object, or array descriptions, one per score from zero."""
    allow_unsure: NotRequired[bool]
    """Also return `unsure` and `probabilities_with_unsure`; the main fields keep their meaning. Off unless set."""


class BoxModel(TypedDict, closed=True):
    """A box question dictionary with `type="box"`."""

    type: Literal["box"]
    instructions: NotRequired[Content | None]
    """What to locate in the request's image, expressed as text, an asset, a JSON object, or an array; optional."""


class _Question(BaseModel):
    """Reject unknown fields and omit optional fields left at their default from the wire form."""

    model_config = ConfigDict(extra="forbid")

    @model_serializer(mode="wrap")
    def _omit_none(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        # An unset optional field (`None`) is left off the wire, while user-supplied `None` values
        # nested inside `criteria`/`instructions` are preserved.
        return {key: value for key, value in handler(self).items() if value is not None}


class Noul(_Question, api.NoulQuestion):
    """A yes/no question with optional descriptions for either outcome.

    See the [noul primitive](https://inola.ai/docs) for details.
    """

    type: Literal["noul"] = "noul"
    instructions: Content | None = None  # pyrefly: ignore[bad-override-mutable-attribute]
    """The question to ask, expressed as text, an asset, a JSON object, or an array; optional when `criteria` describes an outcome."""
    criteria: NoulCriteria | None = None  # pyrefly: ignore[bad-override-mutable-attribute]
    """Optional descriptions of the yes and no outcomes; required when `instructions` is `None`."""
    allow_unsure: bool | None = None
    """Also return `unsure` and `probabilities_with_unsure`; the `noul` value is unchanged. Off unless set."""

    if TYPE_CHECKING:
        # Require instructions or at least one described outcome.
        @overload
        def __init__(self, *, type: Literal["noul"] = ..., instructions: Content, criteria: NoulCriteria | None = ..., allow_unsure: bool | None = ...) -> None: ...
        @overload
        def __init__(self, *, type: Literal["noul"] = ..., instructions: None = ..., criteria: _DescribedTrue | _DescribedFalse, allow_unsure: bool | None = ...) -> None: ...
        def __init__(self, **data: Any) -> None: ...


class Choice(_Question, api.ChoiceQuestion):
    """A question that selects between named alternatives.

    See the [choice primitive](https://inola.ai/docs) for details.
    """

    type: Literal["choice"] = "choice"
    criteria: Mapping[str, Content | None]  # pyrefly: ignore[bad-override-mutable-attribute]
    """A nonempty mapping of labels to text, asset, object, or array descriptions, or `None` for undescribed labels."""
    instructions: Content | None = None  # pyrefly: ignore[bad-override-mutable-attribute]
    """The question to ask, expressed as text, an asset, a JSON object, or an array; optional."""
    allow_unsure: bool | None = None
    """Also return `unsure` and `probabilities_with_unsure`; the main fields keep their meaning. Off unless set."""


class Score(_Question, api.ScoreQuestion):
    """A question that assigns a score using an ordered rubric.

    See the [score primitive](https://inola.ai/docs) for details.
    """

    type: Literal["score"] = "score"
    criteria: Sequence[Content] = Field(min_length=1)  # pyrefly: ignore[bad-override-mutable-attribute]
    """A nonempty, ordered list of text, asset, object, or array descriptions, one per score from zero."""
    instructions: Content | None = None  # pyrefly: ignore[bad-override-mutable-attribute]
    """The question to ask, expressed as text, an asset, a JSON object, or an array; optional."""
    allow_unsure: bool | None = None
    """Also return `unsure` and `probabilities_with_unsure`; the main fields keep their meaning. Off unless set."""


class Box(_Question, wire.BoxQuestion):
    """A question that locates what its instructions describe in the request's image.

    Examples:
        ```python
        from pathlib import Path

        from inola_sdk import Box, BoxAnswer, Image, InolaClient


        def locate_dog(client: InolaClient, photo: Path) -> BoxAnswer:
            result = client.system_one(
                state=Image(photo),
                questions={"dog": Box(instructions="The dog")},
                model="example-model",
            )
            return result.boxes["dog"]
        ```
    """

    type: Literal["box"] = "box"
    instructions: Content | None = None  # pyrefly: ignore[bad-override-mutable-attribute]
    """What to locate in the request's image, expressed as text, an asset, a JSON object, or an array; optional."""


QuestionModel: TypeAlias = NoulModel | ChoiceModel | ScoreModel | BoxModel
"""A question dictionary identified by its `type` key."""
Question: TypeAlias = Noul | Choice | Score | Box | QuestionModel
"""A question object or question dictionary."""
Questions: TypeAlias = Mapping[str, Question]
"""Question inputs keyed by the names used to identify their answers."""
QuestionsLike: TypeAlias = Mapping[str, Question] | Noul | Choice | Score | Box
"""What `questions` accepts: named questions, a `Questionnaire`, or a lone question object, which is a questionnaire of one."""
