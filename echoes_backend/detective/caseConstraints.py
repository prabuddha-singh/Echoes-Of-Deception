# Case generation constraints

MIN_SUSPECTS = 3
MAX_SUSPECTS = 5
EVIDENCE_COUNT = 5


# Approved evidence image identifiers

EVIDENCE_IMAGE_IDS = (
    "knife",
    "handgun",
    "broken_glass",
    "bloodstain",
    "footprint",
    "fingerprint",
    "letter",
    "photograph",
    "medicine_bottle",
    "rope",
    "key",
    "pocket_watch",
    "financial_document",
    "fabric_piece",
)


# Approved suspect portrait identifiers

SUSPECT_IMAGE_IDS = (
    "male_01",
    "male_02",
    "male_03",
    "male_04",
    "female_01",
    "female_02",
    "female_03",
    "female_04",
)


# Approved victim image identifiers

VICTIM_IMAGE_IDS = (
    "victim_male",
    "victim_female",
)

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