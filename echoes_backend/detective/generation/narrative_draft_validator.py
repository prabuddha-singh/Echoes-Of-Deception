
from datetime import datetime

from .narrative_draft import (
    NarrativeDraft
)

from .diversity import (
    NarrativeConfiguration
)

from .canonical_validator import (
    ValidationResult,
    validate_field_type,
    validate_narrative_configuration_integrity
)

from .canonical_constraints import (
    MIN_TIMELINE_EVENTS,
    MAX_TIMELINE_EVENTS,
    MIN_REQUIRED_SOLUTION_FACTS,
    MAX_REQUIRED_SOLUTION_FACTS,
    EVENT_TYPE_DEATH,
    VALID_EVENT_TYPES,
    VICTIM_ID
)


# ==========================================================
# TIMESTAMP VALIDATION
# ==========================================================

def parse_narrative_timestamp(
    value: str,
    path: str,
    expected_year: int,
    errors: list[str]
) -> datetime | None:

    try:

        timestamp = datetime.strptime(
            value,
            "%Y-%m-%dT%H:%M:%S"
        )

    except (ValueError, TypeError):

        errors.append(
            f"{path}: Invalid timestamp format."
        )

        return None

    if timestamp.isoformat() != value:

        errors.append(
            f"{path}: Timestamp must use "
            "YYYY-MM-DDTHH:MM:SS format."
        )

        return None

    if timestamp.year != expected_year:

        errors.append(
            f"{path}: Expected year "
            f"{expected_year}, received "
            f"{timestamp.year}."
        )

    return timestamp


# ==========================================================
# VICTIM VALIDATION
# ==========================================================

def validate_draft_victim(
    draft: NarrativeDraft,
    errors: list[str]
) -> None:

    victim = draft.victim

    if not 18 <= victim.age <= 120:

        errors.append(
            "victim.age: Expected an age "
            "between 18 and 120."
        )

    if victim.gender.strip().lower() not in {
        "male",
        "female"
    }:

        errors.append(
            "victim.gender: Invalid gender."
        )


# ==========================================================
# SUSPECT VALIDATION
# ==========================================================

def validate_draft_suspects(
    draft: NarrativeDraft,
    configuration: NarrativeConfiguration,
    errors: list[str]
) -> None:

    expected_count = configuration.suspect_count

    if len(draft.suspects) != expected_count:

        errors.append(
            f"suspects: Expected "
            f"{expected_count} suspects, received "
            f"{len(draft.suspects)}."
        )

    expected_ids = [

        f"suspect_{index}"

        for index in range(
            1,
            expected_count + 1
        )
    ]

    actual_ids = [
        suspect.id
        for suspect in draft.suspects
    ]

    if actual_ids != expected_ids:

        errors.append(
            "suspects: Suspect IDs must be "
            "unique, sequential and correctly ordered."
        )

    names = [

        suspect.name.strip().casefold()

        for suspect in draft.suspects
    ]

    if len(names) != len(set(names)):

        errors.append(
            "suspects: Duplicate suspect names."
        )

    if draft.victim.name.strip().casefold() in names:

        errors.append(
            "suspects: A suspect cannot share "
            "the victim's name."
        )


# ==========================================================
# PARTICIPANT AND WITNESS REFERENCES
# ==========================================================

def validate_character_references(
    identifiers: list[str],
    valid_ids: set[str],
    path: str,
    errors: list[str]
) -> None:

    if len(identifiers) != len(set(identifiers)):

        errors.append(
            f"{path}: Duplicate character IDs."
        )

    for identifier in identifiers:

        if identifier not in valid_ids:

            errors.append(
                f"{path}: Unknown character "
                f"ID '{identifier}'."
            )


# ==========================================================
# TIMELINE VALIDATION
# ==========================================================

def validate_draft_timeline(
    draft: NarrativeDraft,
    configuration: NarrativeConfiguration,
    errors: list[str]
) -> None:

    timeline = draft.timeline

    if not (
        MIN_TIMELINE_EVENTS
        <= len(timeline)
        <= MAX_TIMELINE_EVENTS
    ):

        errors.append(
            "timeline: Invalid number of events."
        )

    expected_ids = [

        f"event_{index:03d}"

        for index in range(
            1,
            len(timeline) + 1
        )
    ]

    actual_ids = [
        event.id
        for event in timeline
    ]

    if actual_ids != expected_ids:

        errors.append(
            "timeline: Event IDs must be "
            "unique, sequential and correctly ordered."
        )

    valid_character_ids = {

        suspect.id

        for suspect in draft.suspects
    }

    valid_character_ids.add(
        VICTIM_ID
    )

    previous_timestamp = None

    death_events = []

    for event in timeline:

        path = f"timeline[{event.id}]"

        timestamp = parse_narrative_timestamp(

            event.time,

            f"{path}.time",

            configuration.year,

            errors
        )

        if timestamp is not None:

            if (
                previous_timestamp is not None
                and timestamp < previous_timestamp
            ):

                errors.append(
                    f"{path}: Timeline is not "
                    "chronologically ordered."
                )

            previous_timestamp = timestamp

        if event.event_type not in VALID_EVENT_TYPES:

            errors.append(
                f"{path}.event_type: "
                "Invalid event type."
            )

        validate_character_references(

            event.participant_ids,

            valid_character_ids,

            f"{path}.participant_ids",

            errors
        )

        validate_character_references(

            event.witness_ids,

            valid_character_ids,

            f"{path}.witness_ids",

            errors
        )

        if event.event_type == EVENT_TYPE_DEATH:

            death_events.append(event)

    # Validate the crime's declared death timestamp.

    crime_timestamp = parse_narrative_timestamp(

        draft.crime.time_of_death,

        "crime.time_of_death",

        configuration.year,

        errors
    )

    if len(death_events) != 1:

        errors.append(
            "timeline: Expected exactly "
            "one death event."
        )

        return

    death_event = death_events[0]

    if (
        crime_timestamp is not None
        and death_event.time
        != draft.crime.time_of_death
    ):

        errors.append(
            "crime.time_of_death: Timestamp "
            "does not match the death event."
        )

    if VICTIM_ID not in death_event.participant_ids:

        errors.append(
            "timeline: The death event must "
            "include the victim as a participant."
        )


# ==========================================================
# SOLUTION FOUNDATION VALIDATION
# ==========================================================

def validate_draft_solution(
    draft: NarrativeDraft,
    configuration: NarrativeConfiguration,
    errors: list[str]
) -> None:

    solution = draft.solution

    observations = solution.decisive_observations

    if not (
        MIN_REQUIRED_SOLUTION_FACTS
        <= len(observations)
        <= MAX_REQUIRED_SOLUTION_FACTS
    ):

        errors.append(
            "solution.decisive_observations: "
            f"Expected between "
            f"{MIN_REQUIRED_SOLUTION_FACTS} and "
            f"{MAX_REQUIRED_SOLUTION_FACTS} observations."
        )

    normalized_observations = [

        observation.strip().casefold()

        for observation in observations
    ]

    if len(normalized_observations) != len(
        set(normalized_observations)
    ):

        errors.append(
            "solution.decisive_observations: "
            "Duplicate observations."
        )

    expected_innocent_ids = {

        f"suspect_{index}"

        for index in range(
            1,
            configuration.suspect_count + 1
        )

        if f"suspect_{index}"
        != configuration.culprit_id
    }

    exclusion_ids = [

        exclusion.suspect_id

        for exclusion in
        solution.innocent_suspect_exclusions
    ]

    if len(exclusion_ids) != len(set(exclusion_ids)):

        errors.append(
            "solution.innocent_suspect_exclusions: "
            "Duplicate suspect exclusions."
        )

    if set(exclusion_ids) != expected_innocent_ids:

        errors.append(
            "solution.innocent_suspect_exclusions: "
            "Must contain exactly every "
            "innocent suspect."
        )

    if not solution.reasoning_chain:

        errors.append(
            "solution.reasoning_chain: "
            "At least one reasoning step is required."
        )


# ==========================================================
# MAIN NARRATIVE DRAFT VALIDATOR
# ==========================================================

def validate_narrative_draft(

    draft: NarrativeDraft,

    configuration: NarrativeConfiguration

) -> ValidationResult:

    errors = []

    # Validate types before accessing nested fields.

    validate_field_type(

        draft,

        NarrativeDraft,

        "narrative",

        errors
    )

    if errors:

        return ValidationResult(
            errors=errors
        )

    if not validate_narrative_configuration_integrity(

        configuration,

        errors
    ):

        return ValidationResult(
            errors=errors
        )

    validate_draft_victim(
        draft,
        errors
    )

    validate_draft_suspects(
        draft,
        configuration,
        errors
    )

    validate_draft_timeline(
        draft,
        configuration,
        errors
    )

    validate_draft_solution(
        draft,
        configuration,
        errors
    )

    return ValidationResult(
        errors=errors
    )
