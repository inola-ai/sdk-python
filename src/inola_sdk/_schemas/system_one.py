# System One wire types that the Inola OpenAPI document (see `_schemas/api.py`) does not describe:
# per-type answers of `POST /v1/systemone`, box questions and image assets. Kept by hand, first
# generated from the System One schema; tests/test_schema_drift.py checks the answers against the
# OpenAPI `Answer` so a field the API adds or drops is noticed.

from __future__ import annotations

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


class Format(Enum):
    png = "png"
    jpg = "jpg"
    jpeg = "jpeg"


class Asset(BaseModel):
    type: Literal["image"] | None = Field(None, description="Identifies an image asset.", title="Type")
    format: Format | None = Field(
        None, description="The image format, required with data_base64. The actual format is detected from the bytes.", title="Format"
    )
    data_base64: str | None = Field(None, description="Base64-encoded image data.", title="Data Base64")
    part: str | None = Field(
        None, description="In a multipart request, the name of the image part this asset uses. With part, data_base64 is ignored.", title="Part"
    )


class BoxCoordinates(BaseModel):
    top: float = Field(..., description="Top edge of the box, as a fraction of image height from the top (0-1).", examples=[0.2], title="Top")
    bottom: float = Field(
        ..., description="Bottom edge of the box, as a fraction of image height from the top (0-1).", examples=[0.66], title="Bottom"
    )
    left: float = Field(
        ..., description="Left edge of the box, as a fraction of image width from the left (0-1).", examples=[0.19], title="Left"
    )
    right: float = Field(
        ..., description="Right edge of the box, as a fraction of image width from the left (0-1).", examples=[0.68], title="Right"
    )


class BoxQuestion(BaseModel):
    type: Literal["box"] = Field(..., description="Identifies a box question.", title="Type")
    instructions: str | dict[str, Any] | list[Any] | None = Field(None, description="What to locate in the image.", title="Instructions")


class ChoiceAnswer(BaseModel):
    type: Literal["choice"] = Field(..., description="Identifies a selection from the requested choices.", examples=["choice"], title="Type")
    choice: str = Field(
        ...,
        description="The name of the choice with the highest probability among the question's criteria.",
        examples=["angry"],
        title="Choice",
    )
    confidence: float = Field(
        ...,
        description="Confidence in the selected choice, from 0 to 1. Higher values indicate greater certainty; use lower values to flag uncertain selections for review.",
        examples=[0.9],
        title="Confidence",
    )
    probabilities: dict[str, float] = Field(
        ...,
        description="Probability of each choice in criteria, keyed by choice name, from 0 to 1. Shows how likely the alternatives are; values sum to approximately 1.",
        examples=[{"angry": 0.8, "calm": 0.1, "excited": 0.1}],
        title="Probabilities",
    )
    allow_unsure: bool | None = Field(None, description="Whether the service applied allow_unsure to this answer.", title="Allow Unsure")
    unsure: float | None = Field(None, description="Probability that the model is unsure, from 0 to 1, when allow_unsure is set.", title="Unsure")
    probabilities_with_unsure: dict[str, float] | None = Field(
        None, description="Probabilities including unsure, summing to 1, when allow_unsure is set.", title="Probabilities With Unsure"
    )


class NoulAnswer(BaseModel):
    type: Literal["noul"] = Field(..., description="Identifies a yes/no answer.", examples=["noul"], title="Type")
    noul: float = Field(
        ...,
        description="Probability of a yes answer or a true statement, from 0 to 1. Values near 1 favor yes or true, values near 0 favor no or false, and values near 0.5 indicate uncertainty.",
        examples=[0.98],
        title="Noul",
    )
    # Inola extension: echoes the question's allow_unsure as the service applied it (false when it did not apply).
    allow_unsure: bool | None = Field(
        None,
        description="Whether the service applied allow_unsure to this answer. False when it was not requested or could not be applied.",
        examples=[True],
        title="Allow Unsure",
    )
    # Inola extension: present only when allow_unsure was applied.
    unsure: float | None = Field(
        None,
        description="Probability that the model is unsure, from 0 to 1. Present only when the question set allow_unsure.",
        examples=[0.12],
        title="Unsure",
    )
    probabilities_with_unsure: dict[str, float] | None = Field(
        None,
        description="Probabilities of true, false and unsure, summing to 1. Present only when the question set allow_unsure.",
        examples=[{"true": 0.82, "false": 0.06, "unsure": 0.12}],
        title="Probabilities With Unsure",
    )
    threshold: float | None = Field(None, description="Detector answers: the threshold the verdict was made at.", title="Threshold")
    verdict: bool | None = Field(None, description="Detector answers: the verdict at threshold.", title="Verdict")
    verdicts: dict[str, bool] | None = Field(None, description="Detector answers: verdicts at fixed false-positive rates.", title="Verdicts")


class ScoreAnswer(BaseModel):
    type: Literal["score"] = Field(..., description="Identifies a rating against the requested score levels.", examples=["score"], title="Type")
    score: float = Field(
        ...,
        description="Expected score: the probability-weighted average of the rubric levels. May fall between integer levels.",
        examples=[1.7],
        title="Score",
    )
    confidence: float = Field(
        ...,
        description="Confidence in the score, from 0 to 1. Higher values indicate greater certainty; use lower values to flag uncertain ratings for review.",
        examples=[0.9],
        title="Confidence",
    )
    legend: dict[str, str | dict[str, Any] | list[Any]] = Field(
        ...,
        description="The requested criteria mapped to their score levels, so you can interpret the score.",
        examples=[{"0": "Can wait", "1": "Needs attention this week", "2": "Needs attention today"}],
        title="Legend",
    )
    probabilities: dict[str, float] = Field(
        ...,
        description="Probability of each score level, from 0 to 1, using the same keys as legend. Shows how likely the alternatives are; values sum to approximately 1.",
        examples=[{"0": 0.1, "1": 0.1, "2": 0.8}],
        title="Probabilities",
    )
    allow_unsure: bool | None = Field(None, description="Whether the service applied allow_unsure to this answer.", title="Allow Unsure")
    unsure: float | None = Field(None, description="Probability that the model is unsure, from 0 to 1, when allow_unsure is set.", title="Unsure")
    probabilities_with_unsure: dict[str, float] | None = Field(
        None, description="Probabilities including unsure, summing to 1, when allow_unsure is set.", title="Probabilities With Unsure"
    )


class Usage(BaseModel):
    input_tokens: int = Field(
        ..., description="Number of billable input tokens used to evaluate the request.", examples=[120], title="Input Tokens"
    )
    output_tokens: int = Field(
        ...,
        description="Number of output tokens used to answer the questions. Output tokens are currently free of charge.",
        examples=[12],
        title="Output Tokens",
    )


class BoxAnswer(BaseModel):
    type: Literal["box"] = Field(..., description="Identifies a box answer.", examples=["box"], title="Type")
    box: BoxCoordinates = Field(
        ...,
        description="The box's edges as fractions of image height and width, from 0 to 1. Each coordinate is the expected value of its edge's predicted position.",
        examples=[{"bottom": 0.66, "left": 0.19, "right": 0.68, "top": 0.2}],
    )
    confidence: float | None = Field(
        ...,
        description="Confidence for the given box, from 0 to 1, with 1 being more confident. Null when the model does not provide confidence.",
        examples=[None, 0.9],
        title="Confidence",
    )
