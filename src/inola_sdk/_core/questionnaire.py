"""A reusable set of named questions."""

import os
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

from typing_extensions import override

from inola_sdk._core.errors import InolaError
from inola_sdk._core.json import deserialize, serialize
from inola_sdk._core.question_types import Question, QuestionsLike
from inola_sdk._core.questions import normalize_questions


class Questionnaire(Mapping[str, Question]):
    """A questionnaire: questions defined once and reused for any number of documents.

    It is a read-only mapping from names to questions, so it can be passed wherever `questions` is accepted:
    `infer`, `system_one` and `batches.line`. Use `batches.lines` to apply it to a whole set of documents.
    It lives in your code or a JSON file; nothing is stored on the server.

    Examples:
        ```python
        from inola_sdk import InolaClient, Noul, Questionnaire

        review = Questionnaire({"billing": Noul(instructions="Is this about billing?")})
        review.save("review.json")  # later: Questionnaire.load("review.json")

        with InolaClient() as client:
            one = client.infer(state=text, questions=review, model="decider-mini")
            lines = client.batches.lines(review, texts, model="decider-mini")
        ```
    """

    __slots__ = ("_questions",)

    def __init__(self, questions: QuestionsLike) -> None:
        """Validate the questions the way `infer` does; at least one is required. A lone question is a questionnaire of one."""
        self._questions: dict[str, Question] = normalize_questions(questions)

    @override
    def __getitem__(self, name: str) -> Question:
        return self._questions[name]

    @override
    def __iter__(self) -> Iterator[str]:
        return iter(self._questions)

    @override
    def __len__(self) -> int:
        return len(self._questions)

    def __or__(self, other: QuestionsLike) -> "Questionnaire":
        """A new questionnaire with the questions of both; on a repeated name the right one wins."""
        return Questionnaire({**self._questions, **Questionnaire(other)})

    def __repr__(self) -> str:
        return f"Questionnaire({list(self._questions)})"

    def to_dict(self) -> dict[str, Any]:
        """The questions as plain JSON values, in the form `from_dict` and `save` use."""
        return deserialize(serialize(self._questions, exclude_none=False))

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "Questionnaire":
        """Build a questionnaire from the output of `to_dict`; the questions stay as dictionaries."""
        if not isinstance(data, Mapping):
            raise InolaError("A questionnaire must be a mapping of names to questions.")
        return cls(data)

    def save(self, path: str | os.PathLike[str]) -> None:
        """Write the questionnaire to a JSON file."""
        Path(path).write_bytes(serialize(self.to_dict()) + b"\n")

    @classmethod
    def load(cls, path: str | os.PathLike[str]) -> "Questionnaire":
        """Read a questionnaire written by `save`."""
        data = deserialize(Path(path).read_bytes())
        return cls.from_dict(data)
