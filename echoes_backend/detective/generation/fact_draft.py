
from dataclasses import dataclass, asdict
import json

from .canonical import (
    CanonicalParseError,
    deserialize_value,
    reject_duplicate_json_keys,
    reject_invalid_json_constant
)


# ==========================================================
# EVIDENCE DRAFT
# ==========================================================

@dataclass
class EvidenceDraft:

    id: str

    name: str

    image_id: str

    location: str

    physical_description: str

    origin: str

    actual_significance: str

    related_event_ids: list[str]

    related_suspect_ids: list[str]


# ==========================================================
# PUBLIC DISCLOSURE DESTINATION
# ==========================================================

@dataclass
class PublicDisclosureDestination:

    section: str

    target_id: str


# ==========================================================
# AUTHORITATIVE FACT DRAFT
# ==========================================================

@dataclass
class FactDraft:

    id: str

    statement: str

    source_type: str

    source_id: str

    related_event_ids: list[str]

    related_suspect_ids: list[str]

    known_by_suspect_ids: list[str]

    disclosure_stage: str

    public_destinations: list[
        PublicDisclosureDestination
    ]


# ==========================================================
# RED HERRING DRAFT
# ==========================================================

@dataclass
class RedHerringDraft:

    id: str

    suspect_id: str

    suspicious_circumstance: str

    innocent_explanation: str

    misleading_fact_ids: list[str]

    resolving_fact_ids: list[str]


# ==========================================================
# SOLUTION FACT MAPPING
# ==========================================================

@dataclass
class SolutionFactMapping:

    required_fact_ids: list[str]

    supporting_fact_ids: list[str]

    suspect_exclusion_facts: dict[
        str,
        list[str]
    ]

    decisive_observation_fact_ids: list[
        list[str]
    ]


# ==========================================================
# COMPLETE FACT GENERATION DRAFT
# ==========================================================

@dataclass
class InvestigationFactDraft:

    evidence: list[EvidenceDraft]

    facts: list[FactDraft]

    red_herrings: list[RedHerringDraft]

    solution_mapping: SolutionFactMapping

    def to_dict(self) -> dict:

        return asdict(self)

    def to_json(self) -> str:

        return json.dumps(
            self.to_dict(),
            indent=2,
            ensure_ascii=False,
            allow_nan=False
        )

    @classmethod
    def from_dict(cls, data):

        return deserialize_value(
            data,
            cls,
            "investigation"
        )

    @classmethod
    def from_json(cls, raw_json: str):

        if not isinstance(raw_json, str):

            raise CanonicalParseError(
                "JSON input must be a string."
            )

        try:

            data = json.loads(
                raw_json,
                object_pairs_hook=(
                    reject_duplicate_json_keys
                ),
                parse_constant=(
                    reject_invalid_json_constant
                )
            )

        except CanonicalParseError:

            raise

        except json.JSONDecodeError as error:

            raise CanonicalParseError(
                f"Invalid JSON at line "
                f"{error.lineno}, column "
                f"{error.colno}: {error.msg}"
            ) from error

        except ValueError as error:

            raise CanonicalParseError(
                f"JSON decoding failed: {error}"
            ) from error

        except RecursionError as error:

            raise CanonicalParseError(
                "JSON nesting exceeds "
                "the supported depth."
            ) from error

        return cls.from_dict(data)
