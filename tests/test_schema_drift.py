"""The public types against the wire models generated from the Inola OpenAPI document.

`scripts/codegen.sh` regenerates `inola_sdk._schemas.api` from `openapi/openapi.yaml`. Question types subclass
the generated models, so they follow the spec by construction. Answers, `infer` results, usage and model cards
are shaped for Python users, so these tests compare their fields with the spec instead: after a regeneration,
a field the API adds or drops fails here until the public type follows.
"""

import pytest
from pydantic import BaseModel

from inola_sdk import Choice, ChoiceAnswer, InferResponse, InferUsage, ModelMetadata, Noul, NoulAnswer, Score, ScoreAnswer
from inola_sdk._schemas import api


def fields(model: type[BaseModel]) -> set[str]:
    return set(model.model_fields)


@pytest.mark.parametrize(("public", "wire"), [(Noul, api.NoulQuestion), (Choice, api.ChoiceQuestion), (Score, api.ScoreQuestion)])
def test_questions_are_the_spec_questions(public: type[BaseModel], wire: type[BaseModel]) -> None:
    assert issubclass(public, wire)
    assert fields(public) == fields(wire)


def test_answers_cover_the_spec_answer() -> None:
    public = fields(NoulAnswer) | fields(ChoiceAnswer) | fields(ScoreAnswer)
    assert public == fields(api.Answer)


def test_infer_response_follows_the_spec() -> None:
    # `output.answers` is lifted to `answers`.
    assert fields(InferResponse) == fields(api.InferResponse) - {"output"} | {"answers"}
    assert fields(InferUsage) == fields(api.Usage)


def test_model_card_fields_are_in_the_spec() -> None:
    # Prices, limits and versions stay in the raw response; the card keeps what a caller picks a model by.
    assert fields(ModelMetadata) <= fields(api.Model)
