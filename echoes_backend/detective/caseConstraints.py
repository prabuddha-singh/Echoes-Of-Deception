from .imageCatalogue import (
    EVIDENCE_IMAGE_CATALOGUE,
    SUSPECT_IMAGE_CATALOGUE,
    VICTIM_IMAGE_ID,
)


# Case generation constraints

MIN_SUSPECTS = 3
MAX_SUSPECTS = 5
EVIDENCE_COUNT = 5


EVIDENCE_IMAGE_IDS = tuple(EVIDENCE_IMAGE_CATALOGUE)


SUSPECT_IMAGE_IDS = tuple(SUSPECT_IMAGE_CATALOGUE)


VICTIM_IMAGE_IDS = (VICTIM_IMAGE_ID,)

PUBLIC_VICTIM_FIELDS = (
    "name",
    "profile",
    "image_id",
)

PUBLIC_SUSPECT_FIELDS = (
    "id",
    "name",
    "profile",
    "alibi",
    "image_id",
)

PUBLIC_CLUE_FIELDS = (
    "id",
    "name",
    "description",
    "location",
    "observation",
    "relevance",
    "image_id",
)

GEMINI_MODEL = "gemini-3.5-flash"
GROQ_MODEL = "openai/gpt-oss-120b"