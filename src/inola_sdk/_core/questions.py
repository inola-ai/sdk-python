"""Question validation before JSON encoding."""

from collections.abc import Mapping, Sequence

from inola_sdk._core.content_types import Content
from inola_sdk._core.errors import InolaError
from inola_sdk._core.question_types import Box, Choice, Noul, Question, QuestionsLike, Score


SINGLE_QUESTION_NAME = "question"
"""The name a lone question gets as a questionnaire of one; its answer is keyed by it."""


def normalize_questions(questions: QuestionsLike) -> dict[str, Question]:
    """Validate a questionnaire; a lone question is the questionnaire of one, named `SINGLE_QUESTION_NAME`."""
    named: Mapping[str, Question] = {SINGLE_QUESTION_NAME: questions} if isinstance(questions, (Noul, Choice, Score, Box)) else questions
    if not named:
        raise InolaError("At least one question is required.")
    for name, question in named.items():
        if isinstance(question, Choice):
            _validate_choice_criteria(name, question.criteria)
        elif isinstance(question, Noul):
            _validate_noul(name, question.instructions, question.criteria)
        elif not isinstance(question, (Score, Box)):
            if not isinstance(question, dict) or not isinstance(question.get("type"), str) or not question["type"]:
                raise InolaError(f'Question "{name}" must be a question object or a dictionary with a nonempty string "type".')
            if question["type"] in ("choice", "score") and "criteria" not in question:
                raise InolaError(f'Question "{name}" requires "criteria".')
            if question["type"] == "score":
                _validate_score_criteria(name, question["criteria"])
            elif question["type"] == "choice":
                _validate_choice_criteria(name, question["criteria"])
            elif question["type"] == "noul":
                _validate_noul(name, question.get("instructions"), question.get("criteria"))
    return dict(named)


def _validate_score_criteria(name: str, criteria: Sequence[Content]) -> None:
    """Reject a score question with no criteria; at least one score is required."""
    if not criteria:
        raise InolaError(f'Score question "{name}" has no criteria; at least one score is required.')


def _validate_choice_criteria(name: str, criteria: Mapping[str, Content | None]) -> None:
    """Reject a choice question with no criteria; at least one choice is required."""
    if not criteria:
        raise InolaError(f'Choice question "{name}" has no criteria; at least one choice is required.')


def _validate_noul(name: str, instructions: object, criteria: object) -> None:
    """Reject a noul question with non-object criteria or with neither instructions nor a described outcome."""
    if criteria is not None and not isinstance(criteria, Mapping):
        raise InolaError(f'Noul question "{name}" criteria must be an object.')
    if instructions is None and not (isinstance(criteria, Mapping) and any(value is not None for value in criteria.values())):
        raise InolaError(f'Noul question "{name}" has neither instructions nor criteria; at least one is required.')
