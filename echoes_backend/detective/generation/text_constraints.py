from dataclasses import dataclass


@dataclass(frozen=True)
class TextConstraint:

    min_words: int
    max_words: int
    max_characters: int


SUSPECT_PROFILE_CONSTRAINT = TextConstraint(
    min_words=25,
    max_words=35,
    max_characters=230
)


SUSPECT_ALIBI_CONSTRAINT = TextConstraint(
    min_words=15,
    max_words=20,
    max_characters=135
)


SUSPECT_ADDITIONAL_DETAILS_CONSTRAINT = TextConstraint(
    min_words=15,
    max_words=20,
    max_characters=135
)


SUSPECT_TEXT_CONSTRAINTS = {
    "profile": SUSPECT_PROFILE_CONSTRAINT,
    "alibi": SUSPECT_ALIBI_CONSTRAINT,
    "additional_details":
        SUSPECT_ADDITIONAL_DETAILS_CONSTRAINT
}


def validate_text(
    text: str,
    constraint: TextConstraint
) -> bool:

    if not isinstance(text, str):
        return False

    text = text.strip()

    word_count = len(text.split())
    character_count = len(text)

    return (
        constraint.min_words
        <= word_count
        <= constraint.max_words

        and character_count
        <= constraint.max_characters
    )