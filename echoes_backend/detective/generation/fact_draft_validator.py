
from .fact_draft import (
    InvestigationFactDraft
)

from .narrative_draft import (
    NarrativeDraft
)

from .artwork import (
    ArtworkConfiguration
)

from .diversity import (
    NarrativeConfiguration
)

from .narrative_draft_validator import (
    validate_narrative_draft
)

from .canonical_validator import (
    ValidationResult,
    validate_field_type,
    validate_artwork_configuration_integrity
)

from .canonical_constraints import (
    REQUIRED_EVIDENCE_COUNT,
    MIN_CANONICAL_FACTS,
    MAX_CANONICAL_FACTS,
    MIN_RED_HERRINGS,
    MAX_RED_HERRINGS,
    MIN_REQUIRED_SOLUTION_FACTS,
    MAX_REQUIRED_SOLUTION_FACTS,
    VALID_FACT_SOURCE_TYPES,
    VALID_DISCLOSURE_STAGES,
    DISCOVERABLE_DISCLOSURE_STAGES,
    DISCLOSURE_CASE_FILE,
    DISCLOSURE_INTERROGATION,
    VICTIM_ID
)


# ==========================================================
# PUBLIC DISCLOSURE SECTIONS
# ==========================================================

PUBLIC_CASE_SECTIONS = {
    "introduction",
    "crime_scene"
}

PUBLIC_SUSPECT_SECTIONS = {
    "suspect_profile",
    "suspect_alibi",
    "suspect_additional_details"
}


# ==========================================================
# GENERAL VALIDATION HELPERS
# ==========================================================

def validate_references(
    identifiers: list[str],
    valid_ids: set[str],
    path: str,
    errors: list[str],
    require_nonempty: bool = False
) -> None:

    if require_nonempty and not identifiers:

        errors.append(
            f"{path}: At least one reference is required."
        )

    if len(identifiers) != len(set(identifiers)):

        errors.append(
            f"{path}: Duplicate references."
        )

    for identifier in identifiers:

        if identifier not in valid_ids:

            errors.append(
                f"{path}: Unknown ID '{identifier}'."
            )


def validate_sequential_ids(
    actual_ids: list[str],
    expected_ids: list[str],
    path: str,
    errors: list[str]
) -> None:

    if actual_ids != expected_ids:

        errors.append(
            f"{path}: IDs must be unique, "
            "sequential and correctly ordered."
        )


# ==========================================================
# EVIDENCE VALIDATION
# ==========================================================

def validate_evidence_drafts(
    draft: InvestigationFactDraft,
    artwork: ArtworkConfiguration,
    suspect_ids: set[str],
    event_ids: set[str],
    errors: list[str]
) -> None:

    evidence = draft.evidence

    if len(evidence) != REQUIRED_EVIDENCE_COUNT:

        errors.append(
            f"evidence: Expected "
            f"{REQUIRED_EVIDENCE_COUNT} items."
        )

    validate_sequential_ids(

        [item.id for item in evidence],

        [
            f"clue_{index}"
            for index in range(
                1,
                len(evidence) + 1
            )
        ],

        "evidence",

        errors
    )

    image_ids = [
        item.image_id
        for item in evidence
    ]

    validate_references(

        image_ids,

        set(artwork.evidence_image_ids),

        "evidence.image_ids",

        errors
    )

    for item in evidence:

        path = f"evidence[{item.id}]"

        validate_references(

            item.related_event_ids,

            event_ids,

            f"{path}.related_event_ids",

            errors
        )

        validate_references(

            item.related_suspect_ids,

            suspect_ids,

            f"{path}.related_suspect_ids",

            errors
        )


# ==========================================================
# PUBLIC DISCLOSURE VALIDATION
# ==========================================================

def validate_public_destinations(
    fact,
    suspect_ids: set[str],
    evidence_ids: set[str],
    errors: list[str]
) -> None:

    path = f"facts[{fact.id}].public_destinations"

    destinations = fact.public_destinations

    if fact.disclosure_stage == DISCLOSURE_CASE_FILE:

        if not destinations:

            errors.append(
                f"{path}: Case-file facts require "
                "at least one public destination."
            )

    elif destinations:

        errors.append(
            f"{path}: Non-public facts cannot "
            "have public disclosure destinations."
        )

    seen_destinations = set()

    for destination in destinations:

        section = destination.section

        target = destination.target_id

        key = (section, target)

        if key in seen_destinations:

            errors.append(
                f"{path}: Duplicate destination {key}."
            )

        seen_destinations.add(key)

        if section in PUBLIC_CASE_SECTIONS:

            valid_target = target == "case_file"

        elif section == "victim_background":

            valid_target = target == VICTIM_ID

        elif section in PUBLIC_SUSPECT_SECTIONS:

            valid_target = target in suspect_ids

        elif section == "evidence":

            valid_target = target in evidence_ids

        else:

            errors.append(
                f"{path}: Unknown section '{section}'."
            )

            continue

        if not valid_target:

            errors.append(
                f"{path}: Invalid target '{target}' "
                f"for section '{section}'."
            )

    # Public evidence-source facts must appear
    # on their actual source evidence page.

    if (
        fact.source_type == "evidence"
        and fact.disclosure_stage == DISCLOSURE_CASE_FILE
    ):

        required_destination = (
            "evidence",
            fact.source_id
        )

        if required_destination not in seen_destinations:

            errors.append(
                f"{path}: Missing source evidence "
                f"destination '{fact.source_id}'."
            )


# ==========================================================
# FACT VALIDATION
# ==========================================================

def validate_fact_drafts(
    draft: InvestigationFactDraft,
    suspect_ids: set[str],
    event_ids: set[str],
    evidence_ids: set[str],
    errors: list[str]
) -> None:

    facts = draft.facts

    if not (
        MIN_CANONICAL_FACTS
        <= len(facts)
        <= MAX_CANONICAL_FACTS
    ):

        errors.append(
            "facts: Invalid number of canonical facts."
        )

    validate_sequential_ids(

        [fact.id for fact in facts],

        [
            f"fact_{index:03d}"

            for index in range(
                1,
                len(facts) + 1
            )
        ],

        "facts",

        errors
    )

    normalized_statements = [

        fact.statement.strip().casefold()

        for fact in facts
    ]

    if len(normalized_statements) != len(
        set(normalized_statements)
    ):

        errors.append(
            "facts: Duplicate fact statements."
        )

    valid_sources = {

        "evidence": evidence_ids,

        "suspect": suspect_ids,

        "timeline": event_ids,

        "victim": {VICTIM_ID}
    }

    for fact in facts:

        path = f"facts[{fact.id}]"

        if fact.source_type not in VALID_FACT_SOURCE_TYPES:

            errors.append(
                f"{path}.source_type: Invalid source type."
            )

        elif fact.source_id not in valid_sources[
            fact.source_type
        ]:

            errors.append(
                f"{path}.source_id: Invalid source ID."
            )

        if fact.disclosure_stage not in VALID_DISCLOSURE_STAGES:

            errors.append(
                f"{path}.disclosure_stage: Invalid stage."
            )

        validate_references(

            fact.related_event_ids,

            event_ids,

            f"{path}.related_event_ids",

            errors
        )

        validate_references(

            fact.related_suspect_ids,

            suspect_ids,

            f"{path}.related_suspect_ids",

            errors
        )

        validate_references(

            fact.known_by_suspect_ids,

            suspect_ids,

            f"{path}.known_by_suspect_ids",

            errors
        )

        # Every interrogation fact must have
        # an explicitly identified suspect knower.

        if (
            fact.disclosure_stage
            == DISCLOSURE_INTERROGATION

            and not fact.known_by_suspect_ids
        ):

            errors.append(
                f"{path}: Interrogation fact must "
                "be known by at least one suspect."
            )

        # A suspect-source fact must be known
        # by its declared source suspect.

        if (
            fact.source_type == "suspect"

            and fact.source_id
            not in fact.known_by_suspect_ids
        ):

            errors.append(
                f"{path}: Source suspect must "
                "know this fact."
            )

        validate_public_destinations(

            fact,

            suspect_ids,

            evidence_ids,

            errors
        )


# ==========================================================
# EVIDENCE DISCLOSURE COVERAGE
# ==========================================================

def validate_evidence_coverage(
    draft: InvestigationFactDraft,
    errors: list[str]
) -> None:

    disclosed_evidence_ids = set()

    for fact in draft.facts:

        if fact.disclosure_stage != DISCLOSURE_CASE_FILE:

            continue

        for destination in fact.public_destinations:

            if destination.section == "evidence":

                disclosed_evidence_ids.add(
                    destination.target_id
                )

    for evidence in draft.evidence:

        if evidence.id not in disclosed_evidence_ids:

            errors.append(
                f"evidence[{evidence.id}]: "
                "Must disclose at least one public fact."
            )


# ==========================================================
# RED HERRING VALIDATION
# ==========================================================

def validate_red_herring_drafts(
    draft: InvestigationFactDraft,
    innocent_ids: set[str],
    discoverable_fact_ids: set[str],
    errors: list[str]
) -> None:

    red_herrings = draft.red_herrings

    if not (
        MIN_RED_HERRINGS
        <= len(red_herrings)
        <= MAX_RED_HERRINGS
    ):

        errors.append(
            "red_herrings: Invalid number of red herrings."
        )

    validate_sequential_ids(

        [item.id for item in red_herrings],

        [
            f"red_herring_{index:03d}"

            for index in range(
                1,
                len(red_herrings) + 1
            )
        ],

        "red_herrings",

        errors
    )

    for item in red_herrings:

        path = f"red_herrings[{item.id}]"

        if item.suspect_id not in innocent_ids:

            errors.append(
                f"{path}: Must concern an innocent suspect."
            )

        validate_references(

            item.misleading_fact_ids,

            discoverable_fact_ids,

            f"{path}.misleading_fact_ids",

            errors,

            require_nonempty=True
        )

        validate_references(

            item.resolving_fact_ids,

            discoverable_fact_ids,

            f"{path}.resolving_fact_ids",

            errors,

            require_nonempty=True
        )

        if set(item.misleading_fact_ids) & set(
            item.resolving_fact_ids
        ):

            errors.append(
                f"{path}: Misleading and resolving "
                "facts must not overlap."
            )


# ==========================================================
# SOLUTION MAPPING VALIDATION
# ==========================================================

def validate_solution_mapping(
    draft: InvestigationFactDraft,
    narrative: NarrativeDraft,
    innocent_ids: set[str],
    fact_ids: set[str],
    discoverable_fact_ids: set[str],
    errors: list[str]
) -> None:

    mapping = draft.solution_mapping

    required = mapping.required_fact_ids

    supporting = mapping.supporting_fact_ids

    if not (
        MIN_REQUIRED_SOLUTION_FACTS
        <= len(required)
        <= MAX_REQUIRED_SOLUTION_FACTS
    ):

        errors.append(
            "solution_mapping.required_fact_ids: "
            "Invalid number of required facts."
        )

    validate_references(

        required,

        discoverable_fact_ids,

        "solution_mapping.required_fact_ids",

        errors,

        require_nonempty=True
    )

    validate_references(

        supporting,

        fact_ids,

        "solution_mapping.supporting_fact_ids",

        errors
    )

    if set(required) & set(supporting):

        errors.append(
            "solution_mapping: Required and supporting "
            "facts must not overlap."
        )

    interrogation_fact_ids = {

        fact.id

        for fact in draft.facts

        if fact.disclosure_stage
        == DISCLOSURE_INTERROGATION
    }

    if not (
        set(required) & interrogation_fact_ids
    ):

        errors.append(
            "solution_mapping: At least one required "
            "fact must come from interrogation."
        )

    # Every innocent suspect requires discoverable
    # exclusion facts.

    exclusions = mapping.suspect_exclusion_facts

    if set(exclusions) != innocent_ids:

        errors.append(
            "solution_mapping.suspect_exclusion_facts: "
            "Must cover exactly every innocent suspect."
        )

    for suspect_id, exclusion_facts in exclusions.items():

        validate_references(

            exclusion_facts,

            discoverable_fact_ids,

            f"solution_mapping."
            f"suspect_exclusion_facts[{suspect_id}]",

            errors,

            require_nonempty=True
        )

    # Every decisive narrative observation
    # must map to at least one required fact.

    observation_mappings = (
        mapping.decisive_observation_fact_ids
    )

    expected_count = len(
        narrative.solution.decisive_observations
    )

    if len(observation_mappings) != expected_count:

        errors.append(
            "solution_mapping.decisive_observation_fact_ids: "
            f"Expected {expected_count} mappings."
        )

    mapped_required_facts = set()

    for index, observation_facts in enumerate(
        observation_mappings
    ):

        validate_references(

            observation_facts,

            set(required),

            f"solution_mapping."
            f"decisive_observation_fact_ids[{index}]",

            errors,

            require_nonempty=True
        )

        mapped_required_facts.update(
            observation_facts
        )

    if mapped_required_facts != set(required):

        errors.append(
            "solution_mapping: Decisive observation "
            "mappings must cover exactly the required facts."
        )


# ==========================================================
# MAIN FACT DRAFT VALIDATOR
# ==========================================================

def validate_fact_draft(

    draft: InvestigationFactDraft,

    narrative: NarrativeDraft,

    configuration: NarrativeConfiguration,

    artwork: ArtworkConfiguration

) -> ValidationResult:

    errors = []

    # Check nested field types before accessing them.

    validate_field_type(

        draft,

        InvestigationFactDraft,

        "investigation",

        errors
    )

    if errors:

        return ValidationResult(errors=errors)

    # Stage one must already be structurally valid.

    narrative_validation = validate_narrative_draft(

        narrative,

        configuration
    )

    if not narrative_validation.is_valid:

        errors.extend(
            narrative_validation.errors
        )

        return ValidationResult(errors=errors)

    if not validate_artwork_configuration_integrity(

        artwork,

        configuration.suspect_count,

        errors
    ):

        return ValidationResult(errors=errors)

    suspect_ids = {
        suspect.id
        for suspect in narrative.suspects
    }

    innocent_ids = (
        suspect_ids - {configuration.culprit_id}
    )

    event_ids = {
        event.id
        for event in narrative.timeline
    }

    evidence_ids = {
        item.id
        for item in draft.evidence
    }

    fact_ids = {
        fact.id
        for fact in draft.facts
    }

    discoverable_fact_ids = {

        fact.id

        for fact in draft.facts

        if fact.disclosure_stage
        in DISCOVERABLE_DISCLOSURE_STAGES
    }

    validate_evidence_drafts(

        draft,

        artwork,

        suspect_ids,

        event_ids,

        errors
    )

    validate_fact_drafts(

        draft,

        suspect_ids,

        event_ids,

        evidence_ids,

        errors
    )

    validate_evidence_coverage(

        draft,

        errors
    )

    validate_red_herring_drafts(

        draft,

        innocent_ids,

        discoverable_fact_ids,

        errors
    )

    validate_solution_mapping(

        draft,

        narrative,

        innocent_ids,

        fact_ids,

        discoverable_fact_ids,

        errors
    )

    return ValidationResult(errors=errors)
