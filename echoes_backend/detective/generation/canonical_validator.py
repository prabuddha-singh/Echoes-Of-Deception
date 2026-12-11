
from dataclasses import dataclass, fields, is_dataclass
from typing import get_type_hints, get_origin, get_args
from datetime import datetime
from collections import Counter

from .canonical import CanonicalMystery

from .diversity import (
    NarrativeConfiguration,
    YEARS,
    SETTINGS,
    MOTIVES,
    INVESTIGATION_STRUCTURES
)

from .artwork import ArtworkConfiguration

from ..imageCatalogue import (
    EVIDENCE_IMAGE_CATALOGUE,
    SUSPECT_IMAGE_CATALOGUE
)

from .canonical_constraints import (
    MIN_SUSPECTS,
    MAX_SUSPECTS,
    REQUIRED_EVIDENCE_COUNT,
    MIN_TIMELINE_EVENTS,
    MAX_TIMELINE_EVENTS,
    MIN_CANONICAL_FACTS,
    MAX_CANONICAL_FACTS,
    MIN_RED_HERRINGS,
    MAX_RED_HERRINGS,
    MIN_REQUIRED_SOLUTION_FACTS,
    MAX_REQUIRED_SOLUTION_FACTS,

    SUSPECT_ID_PATTERN,
    EVIDENCE_ID_PATTERN,
    TIMELINE_EVENT_ID_PATTERN,
    FACT_ID_PATTERN,
    RED_HERRING_ID_PATTERN,

    FACT_SOURCE_EVIDENCE,
    FACT_SOURCE_SUSPECT,
    FACT_SOURCE_TIMELINE,
    FACT_SOURCE_VICTIM,

    DISCLOSURE_CASE_FILE,
    DISCLOSURE_INTERROGATION,
    DISCLOSURE_SOLUTION_ONLY,

    EVENT_TYPE_DEATH,

    VICTIM_ID,

    is_valid_identifier,
    is_valid_fact_source,
    is_valid_disclosure_stage,
    is_discoverable_stage,
    is_valid_event_type
)


# ==========================================================
# VALIDATION RESULT
# ==========================================================

@dataclass
class ValidationResult:
    errors: list[str]

    @property
    def is_valid(self) -> bool:
        return len(self.errors) == 0


# ==========================================================
# I1.7.1 - DATA TYPE VALIDATION
# ==========================================================

def validate_field_type(
    value,
    expected_type,
    path: str,
    errors: list[str]
) -> None:

    origin = get_origin(expected_type)
    args = get_args(expected_type)

    # Validate lists
    if origin is list:

        if not isinstance(value, list):
            errors.append(f"{path}: Expected list.")
            return

        item_type = args[0]

        for index, item in enumerate(value):
            validate_field_type(
                item,
                item_type,
                f"{path}[{index}]",
                errors
            )

        return

    # Validate dictionaries
    if origin is dict:

        if not isinstance(value, dict):
            errors.append(f"{path}: Expected dictionary.")
            return

        key_type, value_type = args

        for key, item in value.items():

            validate_field_type(
                key,
                key_type,
                f"{path}.key",
                errors
            )

            validate_field_type(
                item,
                value_type,
                f"{path}[{key!r}]",
                errors
            )

        return

    # I1.8R - Validate tuples
    if origin is tuple:

        if not isinstance(value, tuple):
            errors.append(f"{path}: Expected tuple.")
            return

        # Variable-length tuple, e.g. tuple[str, ...]
        if len(args) == 2 and args[1] is Ellipsis:

            for index, item in enumerate(value):
                validate_field_type(
                    item,
                    args[0],
                    f"{path}[{index}]",
                    errors
                )

        # Fixed-length tuple
        else:

            if len(value) != len(args):
                errors.append(
                    f"{path}: Incorrect tuple length."
                )
                return

            for index, (item, item_type) in enumerate(
                zip(value, args)
            ):
                validate_field_type(
                    item,
                    item_type,
                    f"{path}[{index}]",
                    errors
                )

        return

    # Validate nested dataclasses
    if is_dataclass(expected_type):

        if not isinstance(value, expected_type):
            errors.append(
                f"{path}: Expected {expected_type.__name__}."
            )
            return

        type_hints = get_type_hints(expected_type)

        for field in fields(expected_type):

            field_path = f"{path}.{field.name}"

            if not hasattr(value, field.name):
                errors.append(
                    f"{field_path}: Missing field."
                )
                continue

            validate_field_type(
                getattr(value, field.name),
                type_hints[field.name],
                field_path,
                errors
            )

        return

    # Strict primitive type validation
    if type(value) is not expected_type:

        errors.append(
            f"{path}: Expected {expected_type.__name__}, "
            f"received {type(value).__name__}."
        )

        return

    if expected_type is str and not value.strip():

        errors.append(
            f"{path}: String cannot be empty."
        )


# ==========================================================
# I1.7.2 - ENTITY COUNTS
# ==========================================================

def validate_entity_counts(
    mystery: CanonicalMystery,
    errors: list[str]
) -> None:

    constraints = (
        ("suspects", MIN_SUSPECTS, MAX_SUSPECTS),

        (
            "evidence",
            REQUIRED_EVIDENCE_COUNT,
            REQUIRED_EVIDENCE_COUNT
        ),

        (
            "timeline",
            MIN_TIMELINE_EVENTS,
            MAX_TIMELINE_EVENTS
        ),

        (
            "facts",
            MIN_CANONICAL_FACTS,
            MAX_CANONICAL_FACTS
        ),

        (
            "red_herrings",
            MIN_RED_HERRINGS,
            MAX_RED_HERRINGS
        )
    )

    for field_name, minimum, maximum in constraints:

        count = len(
            getattr(mystery, field_name)
        )

        if not minimum <= count <= maximum:

            errors.append(
                f"{field_name}: Expected between "
                f"{minimum} and {maximum} entities, "
                f"received {count}."
            )


# ==========================================================
# I1.7.2 - IDENTIFIERS
# ==========================================================

def validate_entity_identifiers(
    entities: list,
    pattern,
    collection_name: str,
    errors: list[str]
) -> None:

    seen_ids = set()

    for index, entity in enumerate(entities):

        entity_id = entity.id

        if not is_valid_identifier(
            entity_id,
            pattern
        ):
            errors.append(
                f"{collection_name}[{index}]: "
                f"Invalid identifier '{entity_id}'."
            )

        if entity_id in seen_ids:

            errors.append(
                f"{collection_name}[{index}]: "
                f"Duplicate identifier '{entity_id}'."
            )

        seen_ids.add(entity_id)


def validate_all_identifiers(
    mystery: CanonicalMystery,
    errors: list[str]
) -> None:

    collections = (
        (
            mystery.suspects,
            SUSPECT_ID_PATTERN,
            "suspects"
        ),

        (
            mystery.evidence,
            EVIDENCE_ID_PATTERN,
            "evidence"
        ),

        (
            mystery.timeline,
            TIMELINE_EVENT_ID_PATTERN,
            "timeline"
        ),

        (
            mystery.facts,
            FACT_ID_PATTERN,
            "facts"
        ),

        (
            mystery.red_herrings,
            RED_HERRING_ID_PATTERN,
            "red_herrings"
        )
    )

    for entities, pattern, name in collections:

        validate_entity_identifiers(
            entities,
            pattern,
            name,
            errors
        )


# ==========================================================
# I1.8R.4 - NARRATIVE CONFIGURATION INTEGRITY
# ==========================================================

def validate_narrative_configuration_integrity(
    configuration: NarrativeConfiguration,
    errors: list[str]
) -> bool:

    configuration_errors = []

    validate_field_type(
        configuration,
        NarrativeConfiguration,
        "narrative_configuration",
        configuration_errors
    )

    if configuration_errors:

        errors.extend(configuration_errors)

        return False

    if configuration.year not in YEARS:

        configuration_errors.append(
            "narrative_configuration.year: "
            "Invalid year."
        )

    if configuration.setting not in SETTINGS:

        configuration_errors.append(
            "narrative_configuration.setting: "
            "Invalid setting."
        )

    if configuration.motive not in MOTIVES:

        configuration_errors.append(
            "narrative_configuration.motive: "
            "Invalid motive."
        )

    if (
        configuration.investigation_structure
        not in INVESTIGATION_STRUCTURES
    ):

        configuration_errors.append(
            "narrative_configuration."
            "investigation_structure: "
            "Invalid investigation structure."
        )

    if not (
        MIN_SUSPECTS
        <= configuration.suspect_count
        <= MAX_SUSPECTS
    ):

        configuration_errors.append(
            "narrative_configuration.suspect_count: "
            "Invalid suspect count."
        )

    else:

        valid_culprit_ids = {
            f"suspect_{index}"
            for index in range(
                1,
                configuration.suspect_count + 1
            )
        }

        if (
            configuration.culprit_id
            not in valid_culprit_ids
        ):

            configuration_errors.append(
                "narrative_configuration.culprit_id: "
                "Invalid culprit assignment."
            )

    errors.extend(configuration_errors)

    return not configuration_errors


# ==========================================================
# I1.7.3 - NARRATIVE CONFIGURATION COMPLIANCE
# ==========================================================

def validate_narrative_configuration(
    mystery: CanonicalMystery,
    configuration: NarrativeConfiguration,
    errors: list[str]
) -> None:

    if mystery.crime.year != configuration.year:

        errors.append(
            f"crime.year: Expected {configuration.year}, "
            f"received {mystery.crime.year}."
        )

    if (
        len(mystery.suspects)
        != configuration.suspect_count
    ):

        errors.append(
            "suspects: Configuration requires "
            f"{configuration.suspect_count} suspects, "
            f"received {len(mystery.suspects)}."
        )

    if (
        mystery.crime.culprit_id
        != configuration.culprit_id
    ):

        errors.append(
            "crime.culprit_id: Expected "
            f"{configuration.culprit_id}, "
            f"received {mystery.crime.culprit_id}."
        )


def validate_narrative_rules(
    mystery: CanonicalMystery,
    errors: list[str]
) -> None:

    if mystery.crime.year not in YEARS:

        errors.append(
            "crime.year: Year must be between "
            "1940 and 1949."
        )

    suspect_ids = {
        suspect.id
        for suspect in mystery.suspects
    }

    expected_suspect_ids = {
        f"suspect_{index}"
        for index in range(
            1,
            len(mystery.suspects) + 1
        )
    }

    if suspect_ids != expected_suspect_ids:

        errors.append(
            "suspects: Suspect identifiers must "
            "be consecutive starting from suspect_1."
        )

    if mystery.crime.culprit_id not in suspect_ids:

        errors.append(
            "crime.culprit_id: Culprit must "
            "reference an existing suspect."
        )

    if not 1 <= mystery.victim.age <= 120:

        errors.append(
            "victim.age: Invalid victim age."
        )

    for suspect in mystery.suspects:

        if not 18 <= suspect.age <= 120:

            errors.append(
                f"{suspect.id}.age: Invalid suspect age."
            )


# ==========================================================
# I1.8R.4 - ARTWORK CONFIGURATION INTEGRITY
# ==========================================================

def validate_artwork_configuration_integrity(
    configuration: ArtworkConfiguration,
    expected_suspect_count: int,
    errors: list[str]
) -> bool:

    configuration_errors = []

    validate_field_type(
        configuration,
        ArtworkConfiguration,
        "artwork_configuration",
        configuration_errors
    )

    if configuration_errors:

        errors.extend(configuration_errors)

        return False

    evidence_ids = configuration.evidence_image_ids

    suspect_ids = configuration.suspect_image_ids

    # ------------------------------------------------------
    # Evidence pool size
    # ------------------------------------------------------

    if len(evidence_ids) != 28:

        configuration_errors.append(
            "artwork_configuration.evidence_image_ids: "
            "Expected exactly 28 evidence images."
        )

    # ------------------------------------------------------
    # Evidence uniqueness
    # ------------------------------------------------------

    if len(set(evidence_ids)) != len(evidence_ids):

        configuration_errors.append(
            "artwork_configuration.evidence_image_ids: "
            "Duplicate evidence image IDs."
        )

    # ------------------------------------------------------
    # Evidence catalogue membership
    # ------------------------------------------------------

    for image_id in evidence_ids:

        if image_id not in EVIDENCE_IMAGE_CATALOGUE:

            configuration_errors.append(
                "artwork_configuration.evidence_image_ids: "
                f"Unknown evidence image '{image_id}'."
            )

    # ------------------------------------------------------
    # Evidence category distribution
    # ------------------------------------------------------

    expected_categories = {
        image_id.rsplit("_", 1)[0]
        for image_id in EVIDENCE_IMAGE_CATALOGUE
    }

    category_counts = Counter(
        image_id.rsplit("_", 1)[0]

        for image_id in evidence_ids

        if image_id in EVIDENCE_IMAGE_CATALOGUE
    )

    for category in sorted(expected_categories):

        count = category_counts.get(category, 0)

        if count != 2:

            configuration_errors.append(
                "artwork_configuration.evidence_image_ids: "
                f"Category '{category}' must contain "
                f"exactly 2 images, received {count}."
            )

    # ------------------------------------------------------
    # Suspect portrait count
    # ------------------------------------------------------

    if not (
        MIN_SUSPECTS
        <= len(suspect_ids)
        <= MAX_SUSPECTS
    ):

        configuration_errors.append(
            "artwork_configuration.suspect_image_ids: "
            "Invalid portrait count."
        )

    if len(suspect_ids) != expected_suspect_count:

        configuration_errors.append(
            "artwork_configuration.suspect_image_ids: "
            f"Expected {expected_suspect_count} portraits, "
            f"received {len(suspect_ids)}."
        )

    # ------------------------------------------------------
    # Suspect portrait uniqueness
    # ------------------------------------------------------

    if len(set(suspect_ids)) != len(suspect_ids):

        configuration_errors.append(
            "artwork_configuration.suspect_image_ids: "
            "Duplicate suspect image IDs."
        )

    # ------------------------------------------------------
    # Suspect catalogue membership
    # ------------------------------------------------------

    for image_id in suspect_ids:

        if image_id not in SUSPECT_IMAGE_CATALOGUE:

            configuration_errors.append(
                "artwork_configuration.suspect_image_ids: "
                f"Unknown suspect image '{image_id}'."
            )

    errors.extend(configuration_errors)

    return not configuration_errors


# ==========================================================
# I1.7.4 - ARTWORK VALIDATION
# ==========================================================

def validate_artwork_rules(
    mystery: CanonicalMystery,
    errors: list[str]
) -> None:

    used_evidence_images = set()

    used_suspect_images = set()

    for evidence in mystery.evidence:

        image_id = evidence.image_id

        if image_id not in EVIDENCE_IMAGE_CATALOGUE:

            errors.append(
                f"{evidence.id}.image_id: "
                f"Unknown evidence image '{image_id}'."
            )

        if image_id in used_evidence_images:

            errors.append(
                f"{evidence.id}.image_id: "
                f"Duplicate evidence image '{image_id}'."
            )

        used_evidence_images.add(image_id)

    for suspect in mystery.suspects:

        image_id = suspect.image_id

        if image_id not in SUSPECT_IMAGE_CATALOGUE:

            errors.append(
                f"{suspect.id}.image_id: "
                f"Unknown suspect image '{image_id}'."
            )

        if image_id in used_suspect_images:

            errors.append(
                f"{suspect.id}.image_id: "
                f"Duplicate suspect image '{image_id}'."
            )

        used_suspect_images.add(image_id)


def validate_artwork_configuration(
    mystery: CanonicalMystery,
    configuration: ArtworkConfiguration,
    errors: list[str]
) -> None:

    allowed_evidence = set(
        configuration.evidence_image_ids
    )

    allowed_suspects = set(
        configuration.suspect_image_ids
    )

    for evidence in mystery.evidence:

        if evidence.image_id not in allowed_evidence:

            errors.append(
                f"{evidence.id}.image_id: "
                f"Image '{evidence.image_id}' is not "
                "in the selected evidence pool."
            )

    used_suspects = {
        suspect.image_id
        for suspect in mystery.suspects
    }

    missing = allowed_suspects - used_suspects

    unexpected = used_suspects - allowed_suspects

    if missing:

        errors.append(
            "Missing selected suspect images: "
            f"{sorted(missing)}."
        )

    if unexpected:

        errors.append(
            "Unexpected suspect images: "
            f"{sorted(unexpected)}."
        )


def validate_suspect_portrait_compatibility(
    mystery: CanonicalMystery,
    errors: list[str]
) -> None:

    age_ranges = {
        "young": (18, 34),
        "middle": (35, 59),
        "old": (60, 120)
    }

    for suspect in mystery.suspects:

        image_id = suspect.image_id

        if image_id not in SUSPECT_IMAGE_CATALOGUE:
            continue

        parts = image_id.split("_")

        if len(parts) != 3:

            errors.append(
                f"{suspect.id}.image_id: "
                "Invalid portrait identifier format."
            )

            continue

        portrait_gender = parts[0]

        portrait_age_group = parts[1]

        if (
            suspect.gender.strip().lower()
            != portrait_gender
        ):

            errors.append(
                f"{suspect.id}.image_id: "
                "Portrait gender does not match "
                "suspect gender."
            )

        age_range = age_ranges.get(
            portrait_age_group
        )

        if age_range is None:

            errors.append(
                f"{suspect.id}.image_id: "
                "Unknown portrait age group."
            )

            continue

        minimum_age, maximum_age = age_range

        if not (
            minimum_age
            <= suspect.age
            <= maximum_age
        ):

            errors.append(
                f"{suspect.id}.image_id: "
                f"Age {suspect.age} is incompatible "
                f"with portrait group '{portrait_age_group}'."
            )


# ==========================================================
# I1.7.5 - TIMELINE VALIDATION
# ==========================================================

def parse_timestamp(
    timestamp: str,
    path: str,
    errors: list[str]
) -> datetime | None:

    try:

        parsed = datetime.strptime(
            timestamp,
            "%Y-%m-%dT%H:%M:%S"
        )

        if (
            parsed.isoformat(timespec="seconds")
            != timestamp
        ):

            raise ValueError(
                "Incorrect timestamp format."
            )

        return parsed

    except ValueError:

        errors.append(
            f"{path}: Invalid timestamp '{timestamp}'. "
            "Expected YYYY-MM-DDTHH:MM:SS."
        )

        return None


def validate_timeline_chronology(
    mystery: CanonicalMystery,
    errors: list[str]
) -> None:

    previous_timestamp = None

    for event in mystery.timeline:

        timestamp = parse_timestamp(
            event.time,
            f"{event.id}.time",
            errors
        )

        if timestamp is None:
            continue

        if (
            previous_timestamp is not None
            and timestamp < previous_timestamp
        ):

            errors.append(
                f"{event.id}.time: Timeline events "
                "must be chronologically ordered."
            )

        previous_timestamp = timestamp


def validate_timeline_characters(
    mystery: CanonicalMystery,
    errors: list[str]
) -> None:

    valid_character_ids = {
        suspect.id
        for suspect in mystery.suspects
    }

    valid_character_ids.add(VICTIM_ID)

    for event in mystery.timeline:

        reference_fields = (
            (
                "participant_ids",
                event.participant_ids
            ),

            (
                "witness_ids",
                event.witness_ids
            )
        )

        for field_name, references in reference_fields:

            seen_ids = set()

            for character_id in references:

                if (
                    character_id
                    not in valid_character_ids
                ):

                    errors.append(
                        f"{event.id}.{field_name}: "
                        f"Unknown character '{character_id}'."
                    )

                if character_id in seen_ids:

                    errors.append(
                        f"{event.id}.{field_name}: "
                        f"Duplicate character '{character_id}'."
                    )

                seen_ids.add(character_id)


# ==========================================================
# I1.8R.5 - EXPLICIT DEATH EVENT VALIDATION
# ==========================================================

def validate_crime_timestamp(
    mystery: CanonicalMystery,
    errors: list[str]
) -> None:

    death_timestamp = parse_timestamp(
        mystery.crime.time_of_death,
        "crime.time_of_death",
        errors
    )

    if death_timestamp is not None:

        if death_timestamp.year != mystery.crime.year:

            errors.append(
                "crime.time_of_death: Timestamp year "
                "does not match crime year."
            )

    death_events = []

    # Validate event classification
    for event in mystery.timeline:

        if not is_valid_event_type(
            event.event_type
        ):

            errors.append(
                f"{event.id}.event_type: "
                f"Invalid event type '{event.event_type}'."
            )

        if event.event_type == EVENT_TYPE_DEATH:

            death_events.append(event)

    # Exactly one death event must exist
    if len(death_events) != 1:

        errors.append(
            "timeline: Expected exactly one death event, "
            f"received {len(death_events)}."
        )

    # Resolve the explicitly referenced event
    matching_events = [

        event
        for event in mystery.timeline

        if event.id == mystery.crime.death_event_id
    ]

    if len(matching_events) != 1:

        errors.append(
            "crime.death_event_id: Expected exactly one "
            "matching timeline event."
        )

        return

    death_event = matching_events[0]

    # Referenced event must represent the death
    if death_event.event_type != EVENT_TYPE_DEATH:

        errors.append(
            "crime.death_event_id: Referenced event "
            "must have event_type 'death'."
        )

    # Death timestamp must match
    if (
        death_event.time
        != mystery.crime.time_of_death
    ):

        errors.append(
            "crime.time_of_death: Timestamp does not "
            "match the referenced death event."
        )

    # Victim must participate in the death event
    if VICTIM_ID not in death_event.participant_ids:

        errors.append(
            "crime.death_event_id: Victim must "
            "participate in the death event."
        )


# ==========================================================
# I1.7.6 - REFERENCE VALIDATION
# ==========================================================

def validate_references(
    references: list[str],
    valid_ids: set[str],
    path: str,
    errors: list[str]
) -> None:

    seen_ids = set()

    for reference in references:

        if reference not in valid_ids:

            errors.append(
                f"{path}: Unknown reference '{reference}'."
            )

        if reference in seen_ids:

            errors.append(
                f"{path}: Duplicate reference '{reference}'."
            )

        seen_ids.add(reference)


def validate_cross_references(
    mystery: CanonicalMystery,
    errors: list[str]
) -> None:

    suspect_ids = {
        suspect.id
        for suspect in mystery.suspects
    }

    event_ids = {
        event.id
        for event in mystery.timeline
    }

    fact_ids = {
        fact.id
        for fact in mystery.facts
    }

    for suspect in mystery.suspects:

        validate_references(
            suspect.knowledge_fact_ids,
            fact_ids,
            f"{suspect.id}.knowledge_fact_ids",
            errors
        )

    for event in mystery.timeline:

        validate_references(
            event.related_fact_ids,
            fact_ids,
            f"{event.id}.related_fact_ids",
            errors
        )

    for evidence in mystery.evidence:

        validate_references(
            evidence.related_event_ids,
            event_ids,
            f"{evidence.id}.related_event_ids",
            errors
        )

        validate_references(
            evidence.related_suspect_ids,
            suspect_ids,
            f"{evidence.id}.related_suspect_ids",
            errors
        )

        validate_references(
            evidence.disclosed_fact_ids,
            fact_ids,
            f"{evidence.id}.disclosed_fact_ids",
            errors
        )

    for fact in mystery.facts:

        validate_references(
            fact.related_event_ids,
            event_ids,
            f"{fact.id}.related_event_ids",
            errors
        )

        validate_references(
            fact.related_suspect_ids,
            suspect_ids,
            f"{fact.id}.related_suspect_ids",
            errors
        )


def validate_fact_sources(
    mystery: CanonicalMystery,
    errors: list[str]
) -> None:

    source_ids = {

        FACT_SOURCE_EVIDENCE: {
            evidence.id
            for evidence in mystery.evidence
        },

        FACT_SOURCE_SUSPECT: {
            suspect.id
            for suspect in mystery.suspects
        },

        FACT_SOURCE_TIMELINE: {
            event.id
            for event in mystery.timeline
        },

        FACT_SOURCE_VICTIM: {
            VICTIM_ID
        }
    }

    for fact in mystery.facts:

        if not is_valid_fact_source(
            fact.source_type
        ):

            errors.append(
                f"{fact.id}.source_type: "
                f"Invalid source type '{fact.source_type}'."
            )

        else:

            valid_source_ids = source_ids[
                fact.source_type
            ]

            if fact.source_id not in valid_source_ids:

                errors.append(
                    f"{fact.id}.source_id: "
                    f"Unknown {fact.source_type} "
                    f"source '{fact.source_id}'."
                )

        if not is_valid_disclosure_stage(
            fact.disclosure_stage
        ):

            errors.append(
                f"{fact.id}.disclosure_stage: "
                f"Invalid disclosure stage "
                f"'{fact.disclosure_stage}'."
            )


# ==========================================================
# I1.7.7 - FACT DISCLOSURE AND SUSPECT KNOWLEDGE
# ==========================================================

def validate_fact_disclosure(
    mystery: CanonicalMystery,
    errors: list[str]
) -> None:

    facts_by_id = {
        fact.id: fact
        for fact in mystery.facts
    }

    suspects_by_id = {
        suspect.id: suspect
        for suspect in mystery.suspects
    }

    evidence_by_id = {
        evidence.id: evidence
        for evidence in mystery.evidence
    }

    known_fact_ids = {
        fact_id

        for suspect in mystery.suspects

        for fact_id in suspect.knowledge_fact_ids
    }

    # Public evidence disclosure
    for evidence in mystery.evidence:

        if not evidence.disclosed_fact_ids:

            errors.append(
                f"{evidence.id}.disclosed_fact_ids: "
                "Evidence must disclose at least one fact."
            )

        for fact_id in evidence.disclosed_fact_ids:

            fact = facts_by_id.get(fact_id)

            if fact is None:
                continue

            if (
                fact.disclosure_stage
                != DISCLOSURE_CASE_FILE
            ):

                errors.append(
                    f"{evidence.id}.disclosed_fact_ids: "
                    f"Fact '{fact_id}' cannot be disclosed "
                    "through the public case file."
                )

    for fact in mystery.facts:

        # Interrogation facts require knowledgeable suspects
        if (
            fact.disclosure_stage
            == DISCLOSURE_INTERROGATION

            and fact.id not in known_fact_ids
        ):

            errors.append(
                f"{fact.id}: Interrogation fact is "
                "not known by any suspect."
            )

        # Reciprocal suspect knowledge
        if fact.source_type == FACT_SOURCE_SUSPECT:

            suspect = suspects_by_id.get(
                fact.source_id
            )

            if (
                suspect is not None

                and fact.id
                not in suspect.knowledge_fact_ids
            ):

                errors.append(
                    f"{fact.id}: Source suspect "
                    f"'{fact.source_id}' does not know "
                    "this fact."
                )

        # Reciprocal evidence disclosure
        if (
            fact.source_type == FACT_SOURCE_EVIDENCE

            and fact.disclosure_stage
            == DISCLOSURE_CASE_FILE
        ):

            evidence = evidence_by_id.get(
                fact.source_id
            )

            if (
                evidence is not None

                and fact.id
                not in evidence.disclosed_fact_ids
            ):

                errors.append(
                    f"{fact.id}: Source evidence "
                    f"'{fact.source_id}' does not "
                    "disclose this fact."
                )


# ==========================================================
# I1.8R.5 - PUBLIC DISCLOSURE MAPPING
# ==========================================================

def validate_public_fact_disclosure(
    mystery: CanonicalMystery,
    errors: list[str]
) -> None:

    disclosure = mystery.public_fact_disclosure

    facts_by_id = {
        fact.id: fact
        for fact in mystery.facts
    }

    suspect_ids = {
        suspect.id
        for suspect in mystery.suspects
    }

    provided_suspect_ids = set(
        disclosure.suspect_disclosures
    )

    # ------------------------------------------------------
    # Every suspect must have a public disclosure mapping
    # ------------------------------------------------------

    missing_suspects = (
        suspect_ids - provided_suspect_ids
    )

    unexpected_suspects = (
        provided_suspect_ids - suspect_ids
    )

    if missing_suspects:

        errors.append(
            "public_fact_disclosure.suspect_disclosures: "
            "Missing suspect disclosure mappings for "
            f"{sorted(missing_suspects)}."
        )

    if unexpected_suspects:

        errors.append(
            "public_fact_disclosure.suspect_disclosures: "
            "Unknown suspect disclosure mappings for "
            f"{sorted(unexpected_suspects)}."
        )

    # ------------------------------------------------------
    # Collect all non-evidence public sections
    # ------------------------------------------------------

    public_sections = [

        (
            "public_fact_disclosure.introduction_fact_ids",
            disclosure.introduction_fact_ids
        ),

        (
            "public_fact_disclosure.crime_scene_fact_ids",
            disclosure.crime_scene_fact_ids
        ),

        (
            "public_fact_disclosure.victim_background_fact_ids",
            disclosure.victim_background_fact_ids
        )
    ]

    # Add suspect-specific sections
    for suspect_id, suspect_disclosure in (
        disclosure.suspect_disclosures.items()
    ):

        path = (
            "public_fact_disclosure."
            f"suspect_disclosures[{suspect_id}]"
        )

        public_sections.extend([

            (
                f"{path}.profile_fact_ids",
                suspect_disclosure.profile_fact_ids
            ),

            (
                f"{path}.alibi_fact_ids",
                suspect_disclosure.alibi_fact_ids
            ),

            (
                f"{path}.additional_details_fact_ids",
                suspect_disclosure.additional_details_fact_ids
            )
        ])

    # ------------------------------------------------------
    # Establish valid public delivery routes
    # ------------------------------------------------------

    mapped_public_fact_ids = set()

    for path, fact_ids in public_sections:

        validate_references(
            fact_ids,
            set(facts_by_id),
            path,
            errors
        )

        for fact_id in fact_ids:

            fact = facts_by_id.get(fact_id)

            if fact is None:
                continue

            if (
                fact.disclosure_stage
                != DISCLOSURE_CASE_FILE
            ):

                errors.append(
                    f"{path}: Fact '{fact_id}' cannot "
                    "be disclosed through the public "
                    "case file."
                )

                continue

            mapped_public_fact_ids.add(fact_id)

    # Add existing evidence disclosure routes
    for evidence in mystery.evidence:

        for fact_id in evidence.disclosed_fact_ids:

            fact = facts_by_id.get(fact_id)

            if (
                fact is not None

                and fact.disclosure_stage
                == DISCLOSURE_CASE_FILE
            ):

                mapped_public_fact_ids.add(
                    fact_id
                )

    # ------------------------------------------------------
    # Reject public facts without a delivery route
    # ------------------------------------------------------

    for fact in mystery.facts:

        if (
            fact.disclosure_stage
            == DISCLOSURE_CASE_FILE

            and fact.id not in mapped_public_fact_ids
        ):

            errors.append(
                f"{fact.id}: Case-file fact has "
                "no public disclosure route."
            )


# ==========================================================
# I1.8R.5 - RECIPROCAL TIMELINE FACT RELATIONSHIPS
# ==========================================================

def validate_timeline_fact_reciprocity(
    mystery: CanonicalMystery,
    errors: list[str]
) -> None:

    events_by_id = {
        event.id: event
        for event in mystery.timeline
    }

    for fact in mystery.facts:

        if fact.source_type != FACT_SOURCE_TIMELINE:
            continue

        event = events_by_id.get(
            fact.source_id
        )

        # Unknown sources are handled separately
        if event is None:
            continue

        if fact.id not in event.related_fact_ids:

            errors.append(
                f"{fact.id}: Source timeline event "
                f"'{fact.source_id}' does not "
                "reference this fact."
            )


# ==========================================================
# DISCOVERABLE FACT VALIDATION
# ==========================================================

def validate_discoverable_facts(
    fact_ids: list[str],
    facts_by_id: dict,
    path: str,
    errors: list[str]
) -> None:

    validate_references(
        fact_ids,
        set(facts_by_id),
        path,
        errors
    )

    for fact_id in fact_ids:

        fact = facts_by_id.get(fact_id)

        if fact is None:
            continue

        if not is_discoverable_stage(
            fact.disclosure_stage
        ):

            errors.append(
                f"{path}: Fact '{fact_id}' is not "
                "discoverable before accusation."
            )


# ==========================================================
# I1.7.8 - RED HERRING VALIDATION
# ==========================================================

def validate_red_herrings(
    mystery: CanonicalMystery,
    errors: list[str]
) -> None:

    suspect_ids = {
        suspect.id
        for suspect in mystery.suspects
    }

    facts_by_id = {
        fact.id: fact
        for fact in mystery.facts
    }

    for red_herring in mystery.red_herrings:

        path = red_herring.id

        if red_herring.suspect_id not in suspect_ids:

            errors.append(
                f"{path}.suspect_id: Unknown suspect."
            )

        if (
            red_herring.suspect_id
            == mystery.crime.culprit_id
        ):

            errors.append(
                f"{path}.suspect_id: Red herring must "
                "reference an innocent suspect."
            )

        if not red_herring.misleading_fact_ids:

            errors.append(
                f"{path}.misleading_fact_ids: "
                "At least one misleading fact is required."
            )

        if not red_herring.resolving_fact_ids:

            errors.append(
                f"{path}.resolving_fact_ids: "
                "At least one resolving fact is required."
            )

        validate_discoverable_facts(
            red_herring.misleading_fact_ids,
            facts_by_id,
            f"{path}.misleading_fact_ids",
            errors
        )

        validate_discoverable_facts(
            red_herring.resolving_fact_ids,
            facts_by_id,
            f"{path}.resolving_fact_ids",
            errors
        )

        overlapping_facts = (

            set(red_herring.misleading_fact_ids)

            & set(red_herring.resolving_fact_ids)
        )

        if overlapping_facts:

            errors.append(
                f"{path}: Misleading and resolving "
                f"facts overlap: {sorted(overlapping_facts)}."
            )


# ==========================================================
# I1.7.9 - SOLUTION REQUIREMENTS
# ==========================================================

def validate_solution_requirements(
    mystery: CanonicalMystery,
    errors: list[str]
) -> None:

    solution = mystery.solution_requirements

    facts_by_id = {
        fact.id: fact
        for fact in mystery.facts
    }

    innocent_suspect_ids = {

        suspect.id

        for suspect in mystery.suspects

        if suspect.id != mystery.crime.culprit_id
    }

    required_fact_count = len(
        set(solution.required_fact_ids)
    )

    if not (
        MIN_REQUIRED_SOLUTION_FACTS
        <= required_fact_count
        <= MAX_REQUIRED_SOLUTION_FACTS
    ):

        errors.append(
            "solution_requirements.required_fact_ids: "
            f"Expected between "
            f"{MIN_REQUIRED_SOLUTION_FACTS} and "
            f"{MAX_REQUIRED_SOLUTION_FACTS} unique facts, "
            f"received {required_fact_count}."
        )

    # Required facts must be discoverable
    validate_discoverable_facts(
        solution.required_fact_ids,
        facts_by_id,
        "solution_requirements.required_fact_ids",
        errors
    )

    # Supporting facts may contain private information
    validate_references(
        solution.supporting_fact_ids,
        set(facts_by_id),
        "solution_requirements.supporting_fact_ids",
        errors
    )

    overlapping_facts = (

        set(solution.required_fact_ids)

        & set(solution.supporting_fact_ids)
    )

    if overlapping_facts:

        errors.append(
            "solution_requirements: Required and "
            "supporting facts overlap: "
            f"{sorted(overlapping_facts)}."
        )

    # Interrogation must contribute to the intended solution
    has_required_interrogation_fact = any(

        fact_id in facts_by_id

        and facts_by_id[fact_id].disclosure_stage
        == DISCLOSURE_INTERROGATION

        for fact_id in solution.required_fact_ids
    )

    if not has_required_interrogation_fact:

        errors.append(
            "solution_requirements.required_fact_ids: "
            "At least one required interrogation "
            "fact must exist."
        )

    provided_exclusion_ids = set(
        solution.suspect_exclusion_facts
    )

    missing_exclusions = (

        innocent_suspect_ids
        - provided_exclusion_ids
    )

    unexpected_exclusions = (

        provided_exclusion_ids
        - innocent_suspect_ids
    )

    if missing_exclusions:

        errors.append(
            "solution_requirements.suspect_exclusion_facts: "
            "Missing exclusion facts for "
            f"{sorted(missing_exclusions)}."
        )

    if unexpected_exclusions:

        errors.append(
            "solution_requirements.suspect_exclusion_facts: "
            "Unexpected suspect identifiers "
            f"{sorted(unexpected_exclusions)}."
        )

    for suspect_id, fact_ids in (
        solution.suspect_exclusion_facts.items()
    ):

        path = (
            "solution_requirements."
            f"suspect_exclusion_facts[{suspect_id}]"
        )

        if not fact_ids:

            errors.append(
                f"{path}: At least one exclusion "
                "fact is required."
            )

        validate_discoverable_facts(
            fact_ids,
            facts_by_id,
            path,
            errors
        )

    if not solution.reasoning_chain:

        errors.append(
            "solution_requirements.reasoning_chain: "
            "Reasoning chain cannot be empty."
        )


# ==========================================================
# I1.7.10 / I1.8R - COMPLETE CANONICAL VALIDATOR
# ==========================================================

def validate_canonical_mystery(
    mystery: CanonicalMystery,
    configuration: NarrativeConfiguration | None = None,
    artwork_configuration: ArtworkConfiguration | None = None
) -> ValidationResult:

    errors = []

    # ------------------------------------------------------
    # Structural type validation
    # ------------------------------------------------------

    validate_field_type(
        mystery,
        CanonicalMystery,
        "mystery",
        errors
    )

    if errors:

        return ValidationResult(
            errors=errors
        )

    # ------------------------------------------------------
    # Entity validation
    # ------------------------------------------------------

    validate_entity_counts(
        mystery,
        errors
    )

    validate_all_identifiers(
        mystery,
        errors
    )

    # ------------------------------------------------------
    # Narrative validation
    # ------------------------------------------------------

    validate_narrative_rules(
        mystery,
        errors
    )

    if configuration is not None:

        configuration_is_valid = (
            validate_narrative_configuration_integrity(
                configuration,
                errors
            )
        )

        if configuration_is_valid:

            validate_narrative_configuration(
                mystery,
                configuration,
                errors
            )

    # ------------------------------------------------------
    # Artwork validation
    # ------------------------------------------------------

    validate_artwork_rules(
        mystery,
        errors
    )

    validate_suspect_portrait_compatibility(
        mystery,
        errors
    )

    if artwork_configuration is not None:

        artwork_is_valid = (
            validate_artwork_configuration_integrity(
                artwork_configuration,
                len(mystery.suspects),
                errors
            )
        )

        if artwork_is_valid:

            validate_artwork_configuration(
                mystery,
                artwork_configuration,
                errors
            )

    # ------------------------------------------------------
    # Timeline validation
    # ------------------------------------------------------

    validate_timeline_chronology(
        mystery,
        errors
    )

    validate_timeline_characters(
        mystery,
        errors
    )

    validate_crime_timestamp(
        mystery,
        errors
    )

    # ------------------------------------------------------
    # Fact sources and relationships
    # ------------------------------------------------------

    validate_cross_references(
        mystery,
        errors
    )

    validate_fact_sources(
        mystery,
        errors
    )

    validate_fact_disclosure(
        mystery,
        errors
    )

    # I1.8R - Explicit public disclosure
    validate_public_fact_disclosure(
        mystery,
        errors
    )

    # I1.8R - Reciprocal timeline relationships
    validate_timeline_fact_reciprocity(
        mystery,
        errors
    )

    # ------------------------------------------------------
    # Red herrings and solution
    # ------------------------------------------------------

    validate_red_herrings(
        mystery,
        errors
    )

    validate_solution_requirements(
        mystery,
        errors
    )

    return ValidationResult(
        errors=errors
    )
