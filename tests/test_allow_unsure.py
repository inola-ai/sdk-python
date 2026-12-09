"""The Inola `allow_unsure` extension: an optional question flag and two optional answer fields."""

from inola_sdk import Noul, NoulAnswer


def test_allow_unsure_is_omitted_from_the_wire_unless_set() -> None:
    assert Noul(instructions="Is it spam?").model_dump() == {"type": "noul", "instructions": "Is it spam?"}


def test_allow_unsure_true_and_false_are_sent() -> None:
    assert Noul(instructions="Is it spam?", allow_unsure=True).model_dump()["allow_unsure"] is True
    assert Noul(instructions="Is it spam?", allow_unsure=False).model_dump()["allow_unsure"] is False


def test_plain_noul_answer_has_no_unsure_fields() -> None:
    answer = NoulAnswer.model_validate({"type": "noul", "noul": 0.9})
    assert answer.noul == 0.9
    assert answer.allow_unsure is None
    assert answer.unsure is None
    assert answer.probabilities_with_unsure is None


def test_noul_answer_with_unsure_fields() -> None:
    answer = NoulAnswer.model_validate(
        {"type": "noul", "noul": 0.93, "allow_unsure": True, "unsure": 0.12, "probabilities_with_unsure": {"true": 0.82, "false": 0.06, "unsure": 0.12}}
    )
    assert answer.noul == 0.93
    assert answer.allow_unsure is True
    assert answer.unsure == 0.12
    assert answer.probabilities_with_unsure == {"true": 0.82, "false": 0.06, "unsure": 0.12}
