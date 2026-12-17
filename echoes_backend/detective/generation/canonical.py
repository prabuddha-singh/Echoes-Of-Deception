
from dataclasses import dataclass, asdict, fields, is_dataclass
from typing import get_type_hints, get_origin, get_args
import json


# ==========================================================
# CANONICAL PARSING ERROR
# ==========================================================

class CanonicalParseError(ValueError):
    """Raised when canonical mystery data cannot be parsed."""
    pass


# ==========================================================
# CANONICAL CRIME
# ==========================================================

@dataclass
class Crime:
    year: int
    geographical_setting: str
    location: str

    culprit_id: str
    motive: str
    method: str
    time_of_death: str
    actual_sequence: str

    death_event_id: str


# ==========================================================
# CANONICAL VICTIM
# ==========================================================

@dataclass
class Victim:
    name: str
    age: int
    gender: str
    occupation: str

    background: str
    recent_activities: str
    personal_conflicts: str
    concealed_information: str


# ==========================================================
# CANONICAL SUSPECT
# ==========================================================

@dataclass
class Suspect:
    id: str
    name: str
    age: int
    gender: str
    occupation: str
    image_id: str

    background: str
    relationship_to_victim: str
    recent_activities: str
    personal_conflicts: str

    claimed_alibi: str
    actual_whereabouts: str

    concealed_information: str
    knowledge_fact_ids: list[str]


# ==========================================================
# CANONICAL TIMELINE
# ==========================================================

@dataclass
class TimelineEvent:
    id: str
    time: str
    location: str
    description: str

    participant_ids: list[str]
    witness_ids: list[str]
    related_fact_ids: list[str]

    event_type: str


# ==========================================================
# CANONICAL EVIDENCE
# ==========================================================

@dataclass
class Evidence:
    id: str
    name: str
    image_id: str

    location: str
    physical_description: str

    origin: str
    actual_significance: str

    related_event_ids: list[str]
    related_suspect_ids: list[str]
    disclosed_fact_ids: list[str]


# ==========================================================
# CANONICAL FACT
# ==========================================================

@dataclass
class CanonicalFact:
    id: str
    statement: str

    source_type: str
    source_id: str

    related_event_ids: list[str]
    related_suspect_ids: list[str]

    disclosure_stage: str


# ==========================================================
# SUSPECT PUBLIC FACT DISCLOSURE
# ==========================================================

@dataclass
class SuspectFactDisclosure:

    profile_fact_ids: list[str]
    alibi_fact_ids: list[str]
    additional_details_fact_ids: list[str]


# ==========================================================
# COMPLETE PUBLIC CASE FILE DISCLOSURE
# ==========================================================

@dataclass
class PublicFactDisclosure:

    introduction_fact_ids: list[str]
    crime_scene_fact_ids: list[str]
    victim_background_fact_ids: list[str]

    suspect_disclosures: dict[str, SuspectFactDisclosure]


# ==========================================================
# RED HERRING
# ==========================================================

@dataclass
class RedHerring:
    id: str
    suspect_id: str

    suspicious_circumstance: str
    innocent_explanation: str

    misleading_fact_ids: list[str]
    resolving_fact_ids: list[str]


# ==========================================================
# SOLUTION REQUIREMENTS
# ==========================================================

@dataclass
class SolutionRequirements:
    required_fact_ids: list[str]
    supporting_fact_ids: list[str]

    suspect_exclusion_facts: dict[str, list[str]]

    reasoning_chain: list[str]
    explanation: str


# ==========================================================
# STRICT JSON PARSING HELPERS
# ==========================================================

def reject_duplicate_json_keys(pairs):

    result = {}

    for key, value in pairs:

        if key in result:
            raise CanonicalParseError(
                f"Duplicate JSON key '{key}'."
            )

        result[key] = value

    return result


def reject_invalid_json_constant(value):

    raise CanonicalParseError(
        f"Invalid JSON constant '{value}'."
    )


# ==========================================================
# RECURSIVE SCHEMA DESERIALIZATION
# ==========================================================

def deserialize_value(
    value,
    expected_type,
    path: str
):

    origin = get_origin(expected_type)
    args = get_args(expected_type)

    # ------------------------------------------------------
    # Deserialize lists
    # ------------------------------------------------------

    if origin is list:

        if not isinstance(value, list):
            raise CanonicalParseError(
                f"{path}: Expected list, "
                f"received {type(value).__name__}."
            )

        item_type = args[0]

        return [
            deserialize_value(
                item,
                item_type,
                f"{path}[{index}]"
            )
            for index, item in enumerate(value)
        ]

    # ------------------------------------------------------
    # Deserialize dictionaries
    # ------------------------------------------------------

    if origin is dict:

        if not isinstance(value, dict):
            raise CanonicalParseError(
                f"{path}: Expected dictionary, "
                f"received {type(value).__name__}."
            )

        key_type, value_type = args

        result = {}

        for key, item in value.items():

            parsed_key = deserialize_value(
                key,
                key_type,
                f"{path}.key"
            )

            parsed_value = deserialize_value(
                item,
                value_type,
                f"{path}[{key!r}]"
            )

            result[parsed_key] = parsed_value

        return result

    # ------------------------------------------------------
    # Deserialize nested dataclasses
    # ------------------------------------------------------

    if is_dataclass(expected_type):

        if not isinstance(value, dict):
            raise CanonicalParseError(
                f"{path}: Expected object for "
                f"{expected_type.__name__}, "
                f"received {type(value).__name__}."
            )

        expected_fields = {
            field.name
            for field in fields(expected_type)
        }

        provided_fields = set(value.keys())

        missing_fields = (
            expected_fields - provided_fields
        )

        unexpected_fields = (
            provided_fields - expected_fields
        )

        if missing_fields:
            raise CanonicalParseError(
                f"{path}: Missing required fields "
                f"{sorted(missing_fields)}."
            )

        if unexpected_fields:
            raise CanonicalParseError(
                f"{path}: Unexpected fields "
                f"{sorted(unexpected_fields, key=repr)}."
            )

        type_hints = get_type_hints(expected_type)

        parsed_fields = {}

        for field in fields(expected_type):

            field_name = field.name

            parsed_fields[field_name] = deserialize_value(
                value[field_name],
                type_hints[field_name],
                f"{path}.{field_name}"
            )

        return expected_type(**parsed_fields)

    # ------------------------------------------------------
    # Deserialize primitive values
    # ------------------------------------------------------

    if expected_type in (str, int, float, bool):

        if type(value) is not expected_type:
            raise CanonicalParseError(
                f"{path}: Expected "
                f"{expected_type.__name__}, "
                f"received {type(value).__name__}."
            )

        return value

    # ------------------------------------------------------
    # Reject unsupported schema types
    # ------------------------------------------------------

    raise CanonicalParseError(
        f"{path}: Unsupported schema type "
        f"'{expected_type}'."
    )


# ==========================================================
# COMPLETE CANONICAL MYSTERY
# ==========================================================

@dataclass
class CanonicalMystery:

    title: str

    crime: Crime
    victim: Victim

    suspects: list[Suspect]
    timeline: list[TimelineEvent]
    evidence: list[Evidence]
    facts: list[CanonicalFact]
    red_herrings: list[RedHerring]

    solution_requirements: SolutionRequirements

    public_fact_disclosure: PublicFactDisclosure

    # ------------------------------------------------------
    # SERIALIZATION
    # ------------------------------------------------------

    def to_dict(self) -> dict:

        return asdict(self)

    def to_json(self) -> str:

        return json.dumps(
            self.to_dict(),
            indent=2,
            ensure_ascii=False,
            allow_nan=False
        )

    # ------------------------------------------------------
    # DESERIALIZATION
    # ------------------------------------------------------

    @classmethod
    def from_dict(cls, data: dict):

        return deserialize_value(
            data,
            cls,
            "mystery"
        )

    @classmethod
    def from_json(cls, json_data: str):

        if not isinstance(json_data, str):

            raise CanonicalParseError(
                "Expected JSON string, "
                f"received {type(json_data).__name__}."
            )

        try:

            data = json.loads(
                json_data,
                object_pairs_hook=reject_duplicate_json_keys,
                parse_constant=reject_invalid_json_constant
            )

        except CanonicalParseError:
            raise

        except json.JSONDecodeError as error:

            raise CanonicalParseError(
                f"Invalid JSON at line {error.lineno}, "
                f"column {error.colno}: {error.msg}."
            ) from error

        except ValueError as error:

            raise CanonicalParseError(
                f"JSON decoding failed: {error}"
            ) from error

        except RecursionError as error:

            raise CanonicalParseError(
                f"JSON nesting exceeds the maximum depth"
            ) from error

        return cls.from_dict(data)
