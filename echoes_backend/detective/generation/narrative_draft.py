
from dataclasses import dataclass, asdict
import json

from .canonical import (
    CanonicalParseError,
    deserialize_value,
    reject_duplicate_json_keys,
    reject_invalid_json_constant
)


@dataclass
class CrimeDraft:

    geographical_setting: str
    location: str
    motive_explanation: str
    method: str
    time_of_death: str
    actual_sequence: str


@dataclass
class VictimDraft:

    name: str
    age: int
    gender: str
    occupation: str
    background: str
    recent_activities: str
    personal_conflicts: str
    concealed_information: str


@dataclass
class SuspectDraft:

    id: str
    name: str
    occupation: str
    background: str
    relationship_to_victim: str
    recent_activities: str
    personal_conflicts: str
    claimed_alibi: str
    actual_whereabouts: str
    concealed_information: str


@dataclass
class TimelineEventDraft:

    id: str
    time: str
    location: str
    description: str
    participant_ids: list[str]
    witness_ids: list[str]
    event_type: str


@dataclass
class SuspectExclusionDraft:

    suspect_id: str
    suspicious_circumstance: str
    innocent_explanation: str
    verifiable_exclusion: str


@dataclass
class SolutionDraft:

    culprit_deduction: str
    decisive_observations: list[str]
    innocent_suspect_exclusions: list[
        SuspectExclusionDraft
    ]
    reasoning_chain: list[str]


@dataclass
class NarrativeDraft:

    title: str
    crime: CrimeDraft
    victim: VictimDraft
    suspects: list[SuspectDraft]
    timeline: list[TimelineEventDraft]
    solution: SolutionDraft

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
            "narrative"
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
                f"JSON nesting exceeds the maximum depth"
            ) from error

        return cls.from_dict(data)
