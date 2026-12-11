import re


# ==========================================================
# ENTITY COUNTS
# ==========================================================

MIN_SUSPECTS = 3
MAX_SUSPECTS = 5

REQUIRED_EVIDENCE_COUNT = 5

MIN_TIMELINE_EVENTS = 5
MAX_TIMELINE_EVENTS = 12

MIN_CANONICAL_FACTS = 12
MAX_CANONICAL_FACTS = 25

MIN_RED_HERRINGS = 1
MAX_RED_HERRINGS = 3

MIN_REQUIRED_SOLUTION_FACTS = 3
MAX_REQUIRED_SOLUTION_FACTS = 6


# ==========================================================
# FACT SOURCE TYPES
# ==========================================================

FACT_SOURCE_EVIDENCE = "evidence"
FACT_SOURCE_SUSPECT = "suspect"
FACT_SOURCE_TIMELINE = "timeline"
FACT_SOURCE_VICTIM = "victim"


VALID_FACT_SOURCE_TYPES = frozenset({
    FACT_SOURCE_EVIDENCE,
    FACT_SOURCE_SUSPECT,
    FACT_SOURCE_TIMELINE,
    FACT_SOURCE_VICTIM
})


# ==========================================================
# FACT DISCLOSURE STAGES
# ==========================================================

DISCLOSURE_CASE_FILE = "case_file"
DISCLOSURE_INTERROGATION = "interrogation"
DISCLOSURE_SOLUTION_ONLY = "solution_only"


VALID_DISCLOSURE_STAGES = frozenset({
    DISCLOSURE_CASE_FILE,
    DISCLOSURE_INTERROGATION,
    DISCLOSURE_SOLUTION_ONLY
})


DISCOVERABLE_DISCLOSURE_STAGES = frozenset({
    DISCLOSURE_CASE_FILE,
    DISCLOSURE_INTERROGATION
})


# ==========================================================
# IDENTIFIER PATTERNS
# ==========================================================

VICTIM_ID = "victim"

SUSPECT_ID_PATTERN = re.compile(
    r"suspect_[1-5]"
)

EVIDENCE_ID_PATTERN = re.compile(
    r"clue_[1-5]"
)

TIMELINE_EVENT_ID_PATTERN = re.compile(
    r"event_[0-9]{3}"
)

FACT_ID_PATTERN = re.compile(
    r"fact_[0-9]{3}"
)

RED_HERRING_ID_PATTERN = re.compile(
    r"red_herring_[0-9]{3}"
)


# ==========================================================
# SHARED VALIDATION HELPERS
# ==========================================================

def is_valid_identifier(
    identifier: str,
    pattern: re.Pattern
) -> bool:

    return (
        isinstance(identifier, str)
        and pattern.fullmatch(identifier) is not None
    )


def is_discoverable_stage(stage: str) -> bool:

    return (
        isinstance(stage, str)
        and stage in DISCOVERABLE_DISCLOSURE_STAGES
    )


def is_valid_fact_source(source_type: str) -> bool:

    return (
        isinstance(source_type, str)
        and source_type in VALID_FACT_SOURCE_TYPES
    )


def is_valid_disclosure_stage(stage: str) -> bool:

    return (
        isinstance(stage, str)
        and stage in VALID_DISCLOSURE_STAGES
    )
    
# ==========================================================
# TIMELINE EVENT TYPES
# ==========================================================

EVENT_TYPE_GENERAL = "general"
EVENT_TYPE_DEATH = "death"


VALID_EVENT_TYPES = frozenset({
    EVENT_TYPE_GENERAL,
    EVENT_TYPE_DEATH
})


def is_valid_event_type(event_type: str) -> bool:

    return (
        isinstance(event_type, str)
        and event_type in VALID_EVENT_TYPES
    )