
from dataclasses import asdict

from .canonical import (
    CanonicalMystery,
    Crime,
    Victim,
    Suspect,
    TimelineEvent,
    Evidence,
    CanonicalFact,
    RedHerring,
    SolutionRequirements,
    PublicFactDisclosure,
    SuspectFactDisclosure
)

from .narrative_draft import NarrativeDraft

from .fact_draft import InvestigationFactDraft

from .diversity import NarrativeConfiguration

from .artwork import ArtworkConfiguration

from .suspect_configuration import (
    SuspectConfiguration,
    get_portrait_demographics,
    AGE_GROUP_RANGES
)

from .fact_draft_validator import (
    validate_fact_draft
)

from .canonical_validator import (
    validate_canonical_mystery
)

from .canonical_constraints import (
    EVENT_TYPE_DEATH,
    DISCLOSURE_CASE_FILE
)


# ==========================================================
# ASSEMBLY EXCEPTION
# ==========================================================

class CanonicalAssemblyError(ValueError):

    def __init__(
        self,
        stage: str,
        errors: list[str]
    ):

        self.stage = stage

        self.errors = list(errors)

        super().__init__(
            f"{stage}:\n" + "\n".join(self.errors)
        )


# ==========================================================
# SUSPECT CONFIGURATION VALIDATION
# ==========================================================

def validate_suspect_configurations(
    configurations: tuple[SuspectConfiguration, ...],
    narrative: NarrativeDraft,
    artwork: ArtworkConfiguration
) -> None:

    errors = []

    if not isinstance(configurations, tuple):

        raise CanonicalAssemblyError(
            "suspect_configuration",
            ["Suspect configurations must be a tuple."]
        )

    if any(
        not isinstance(item, SuspectConfiguration)
        for item in configurations
    ):

        raise CanonicalAssemblyError(
            "suspect_configuration",
            ["Invalid suspect configuration object."]
        )

    expected_ids = tuple(
        suspect.id
        for suspect in narrative.suspects
    )

    actual_ids = tuple(
        item.id
        for item in configurations
    )

    if actual_ids != expected_ids:

        errors.append(
            "Suspect configuration IDs do not "
            "match the narrative suspects."
        )

    actual_portraits = tuple(
        item.image_id
        for item in configurations
    )

    if actual_portraits != artwork.suspect_image_ids:

        errors.append(
            "Suspect configuration portraits do not "
            "match the selected artwork."
        )

    for item in configurations:

        path = f"suspect_configuration[{item.id}]"

        try:

            gender, age_group = (
                get_portrait_demographics(
                    item.image_id
                )
            )

        except ValueError as error:

            errors.append(
                f"{path}: {error}"
            )

            continue

        if item.gender != gender:

            errors.append(
                f"{path}: Portrait gender mismatch."
            )

        if item.age_group != age_group:

            errors.append(
                f"{path}: Portrait age group mismatch."
            )

        minimum_age, maximum_age = (
            AGE_GROUP_RANGES[age_group]
        )

        if (
            type(item.age) is not int

            or not minimum_age
            <= item.age
            <= maximum_age
        ):

            errors.append(
                f"{path}: Invalid age for portrait."
            )

    if errors:

        raise CanonicalAssemblyError(
            "suspect_configuration",
            errors
        )


# ==========================================================
# DERIVE SUSPECT KNOWLEDGE RELATIONSHIPS
# ==========================================================

def build_suspect_knowledge(
    narrative: NarrativeDraft,
    investigation: InvestigationFactDraft
) -> dict[str, list[str]]:

    knowledge = {

        suspect.id: []

        for suspect in narrative.suspects
    }

    for fact in investigation.facts:

        for suspect_id in fact.known_by_suspect_ids:

            knowledge[suspect_id].append(
                fact.id
            )

    return knowledge


# ==========================================================
# DERIVE EVIDENCE DISCLOSURE RELATIONSHIPS
# ==========================================================

def build_evidence_disclosures(
    investigation: InvestigationFactDraft
) -> dict[str, list[str]]:

    disclosures = {

        evidence.id: []

        for evidence in investigation.evidence
    }

    for fact in investigation.facts:

        if fact.disclosure_stage != DISCLOSURE_CASE_FILE:

            continue

        for destination in fact.public_destinations:

            if destination.section == "evidence":

                disclosures[
                    destination.target_id
                ].append(fact.id)

    return disclosures


# ==========================================================
# DERIVE TIMELINE RELATIONSHIPS
# ==========================================================

def build_timeline_relationships(
    narrative: NarrativeDraft,
    investigation: InvestigationFactDraft
) -> dict[str, list[str]]:

    relationships = {

        event.id: []

        for event in narrative.timeline
    }

    for fact in investigation.facts:

        # Preserve explicitly related events.

        event_ids = set(
            fact.related_event_ids
        )

        # FD-01:
        # A timeline source is also an authoritative
        # event-to-fact relationship.

        if fact.source_type == "timeline":

            event_ids.add(
                fact.source_id
            )

        # Iterate in narrative order for determinism.

        for event in narrative.timeline:

            if event.id in event_ids:

                relationships[event.id].append(
                    fact.id
                )

    return relationships


# ==========================================================
# BUILD PUBLIC FACT DISCLOSURE
# ==========================================================

def build_public_fact_disclosure(
    narrative: NarrativeDraft,
    investigation: InvestigationFactDraft
) -> PublicFactDisclosure:

    disclosure = PublicFactDisclosure(

        introduction_fact_ids=[],

        crime_scene_fact_ids=[],

        victim_background_fact_ids=[],

        suspect_disclosures={

            suspect.id: SuspectFactDisclosure(

                profile_fact_ids=[],

                alibi_fact_ids=[],

                additional_details_fact_ids=[]
            )

            for suspect in narrative.suspects
        }
    )

    for fact in investigation.facts:

        if fact.disclosure_stage != DISCLOSURE_CASE_FILE:

            continue

        for destination in fact.public_destinations:

            section = destination.section

            target = destination.target_id

            if section == "introduction":

                disclosure.introduction_fact_ids.append(
                    fact.id
                )

            elif section == "crime_scene":

                disclosure.crime_scene_fact_ids.append(
                    fact.id
                )

            elif section == "victim_background":

                disclosure.victim_background_fact_ids.append(
                    fact.id
                )

            elif section == "suspect_profile":

                disclosure.suspect_disclosures[
                    target
                ].profile_fact_ids.append(
                    fact.id
                )

            elif section == "suspect_alibi":

                disclosure.suspect_disclosures[
                    target
                ].alibi_fact_ids.append(
                    fact.id
                )

            elif section == "suspect_additional_details":

                disclosure.suspect_disclosures[
                    target
                ].additional_details_fact_ids.append(
                    fact.id
                )

            # Evidence destinations are handled
            # separately in build_evidence_disclosures().

    return disclosure


# ==========================================================
# MAIN CANONICAL ASSEMBLER
# ==========================================================

def assemble_canonical_mystery(

    narrative: NarrativeDraft,

    investigation: InvestigationFactDraft,

    configuration: NarrativeConfiguration,

    artwork: ArtworkConfiguration,

    suspect_configurations: tuple[
        SuspectConfiguration, ...
    ]

) -> CanonicalMystery:

    # ======================================================
    # STAGE 1 - VALIDATE ALL INPUTS
    # ======================================================

    validation = validate_fact_draft(

        investigation,

        narrative,

        configuration,

        artwork
    )

    if not validation.is_valid:

        raise CanonicalAssemblyError(

            "draft_validation",

            validation.errors
        )

    validate_suspect_configurations(

        suspect_configurations,

        narrative,

        artwork
    )

    # ======================================================
    # STAGE 2 - DERIVE RELATIONSHIPS
    # ======================================================

    knowledge = build_suspect_knowledge(

        narrative,

        investigation
    )

    evidence_disclosures = (
        build_evidence_disclosures(
            investigation
        )
    )

    timeline_relationships = (
        build_timeline_relationships(

            narrative,

            investigation
        )
    )

    public_disclosure = (
        build_public_fact_disclosure(

            narrative,

            investigation
        )
    )

    demographics = {

        item.id: item

        for item in suspect_configurations
    }

    death_event = next(

        event

        for event in narrative.timeline

        if event.event_type == EVENT_TYPE_DEATH
    )

    # ======================================================
    # STAGE 3 - ASSEMBLE CRIME
    # ======================================================

    crime = Crime(

        year=configuration.year,

        geographical_setting=(
            narrative.crime.geographical_setting
        ),

        location=narrative.crime.location,

        culprit_id=configuration.culprit_id,

        motive=narrative.crime.motive_explanation,

        method=narrative.crime.method,

        time_of_death=narrative.crime.time_of_death,

        actual_sequence=narrative.crime.actual_sequence,

        death_event_id=death_event.id
    )

    # ======================================================
    # STAGE 4 - ASSEMBLE VICTIM
    # ======================================================

    victim = Victim(
        **asdict(narrative.victim)
    )

    # ======================================================
    # STAGE 5 - ASSEMBLE SUSPECTS
    # ======================================================

    suspects = []

    for draft in narrative.suspects:

        demographic = demographics[draft.id]

        suspect = Suspect(

            **asdict(draft),

            age=demographic.age,

            gender=demographic.gender,

            image_id=demographic.image_id,

            knowledge_fact_ids=list(
                knowledge[draft.id]
            )
        )

        suspects.append(suspect)

    # ======================================================
    # STAGE 6 - ASSEMBLE TIMELINE
    # ======================================================

    timeline = []

    for draft in narrative.timeline:

        event = TimelineEvent(

            **asdict(draft),

            related_fact_ids=list(
                timeline_relationships[draft.id]
            )
        )

        timeline.append(event)

    # ======================================================
    # STAGE 7 - ASSEMBLE EVIDENCE
    # ======================================================

    evidence = []

    for draft in investigation.evidence:

        item = Evidence(

            **asdict(draft),

            disclosed_fact_ids=list(
                evidence_disclosures[draft.id]
            )
        )

        evidence.append(item)

    # ======================================================
    # STAGE 8 - ASSEMBLE CANONICAL FACTS
    # ======================================================

    facts = []

    for draft in investigation.facts:

        fact = CanonicalFact(

            id=draft.id,

            statement=draft.statement,

            source_type=draft.source_type,

            source_id=draft.source_id,

            related_event_ids=list(
                draft.related_event_ids
            ),

            related_suspect_ids=list(
                draft.related_suspect_ids
            ),

            disclosure_stage=draft.disclosure_stage
        )

        facts.append(fact)

    # ======================================================
    # STAGE 9 - ASSEMBLE RED HERRINGS
    # ======================================================

    red_herrings = [

        RedHerring(
            **asdict(draft)
        )

        for draft in investigation.red_herrings
    ]

    # ======================================================
    # STAGE 10 - ASSEMBLE SOLUTION
    # ======================================================

    mapping = investigation.solution_mapping

    solution = SolutionRequirements(

        required_fact_ids=list(
            mapping.required_fact_ids
        ),

        supporting_fact_ids=list(
            mapping.supporting_fact_ids
        ),

        suspect_exclusion_facts={

            suspect_id: list(fact_ids)

            for suspect_id, fact_ids

            in mapping.suspect_exclusion_facts.items()
        },

        reasoning_chain=list(
            narrative.solution.reasoning_chain
        ),

        explanation=(
            narrative.solution.culprit_deduction
        )
    )

    # ======================================================
    # STAGE 11 - CONSTRUCT CANONICAL MYSTERY
    # ======================================================

    mystery = CanonicalMystery(

        title=narrative.title,

        crime=crime,

        victim=victim,

        suspects=suspects,

        timeline=timeline,

        evidence=evidence,

        facts=facts,

        red_herrings=red_herrings,

        solution_requirements=solution,

        public_fact_disclosure=public_disclosure
    )

    # ======================================================
    # STAGE 12 - FINAL CANONICAL VALIDATION
    # ======================================================

    final_validation = validate_canonical_mystery(

        mystery,

        configuration,

        artwork
    )

    if not final_validation.is_valid:

        raise CanonicalAssemblyError(

            "canonical_validation",

            final_validation.errors
        )

    return mystery
