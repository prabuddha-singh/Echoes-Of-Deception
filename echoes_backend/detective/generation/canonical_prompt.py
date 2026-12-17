
from dataclasses import asdict, fields, is_dataclass
from typing import get_type_hints, get_origin, get_args

import json

from .canonical import CanonicalMystery

from .diversity import NarrativeConfiguration

from .artwork import ArtworkConfiguration

from .canonical_validator import (
    validate_narrative_configuration_integrity,
    validate_artwork_configuration_integrity
)

from ..imageCatalogue import (
    EVIDENCE_IMAGE_CATALOGUE,
    SUSPECT_IMAGE_CATALOGUE
)

from .canonical_constraints import (
    MIN_TIMELINE_EVENTS,
    MAX_TIMELINE_EVENTS,
    MIN_CANONICAL_FACTS,
    MAX_CANONICAL_FACTS,
    MIN_RED_HERRINGS,
    MAX_RED_HERRINGS,
    MIN_REQUIRED_SOLUTION_FACTS,
    MAX_REQUIRED_SOLUTION_FACTS,
    REQUIRED_EVIDENCE_COUNT,

    FACT_SOURCE_EVIDENCE,
    FACT_SOURCE_SUSPECT,
    FACT_SOURCE_TIMELINE,
    FACT_SOURCE_VICTIM,

    DISCLOSURE_CASE_FILE,
    DISCLOSURE_INTERROGATION,
    DISCLOSURE_SOLUTION_ONLY,

    EVENT_TYPE_GENERAL,
    EVENT_TYPE_DEATH,

    VICTIM_ID
)


# ==========================================================
# PROMPT CONFIGURATION ERROR
# ==========================================================

class CanonicalPromptError(ValueError):
    """Raised when a canonical prompt cannot be constructed."""
    pass


# ==========================================================
# JSON SERIALIZATION HELPER
# ==========================================================

def format_json(data) -> str:

    return json.dumps(
        data,
        ensure_ascii=False,
        separators=(",", ":")
    )


# ==========================================================
# I1.9.2 - DYNAMIC SCHEMA GENERATION
# ==========================================================

def build_schema(expected_type) -> dict:

    origin = get_origin(expected_type)
    args = get_args(expected_type)

    # ------------------------------------------------------
    # List schema
    # ------------------------------------------------------

    if origin is list:

        return {
            "type": "array",
            "items": build_schema(args[0])
        }

    # ------------------------------------------------------
    # Dictionary schema
    # ------------------------------------------------------

    if origin is dict:

        key_type, value_type = args

        if key_type is not str:

            raise CanonicalPromptError(
                "JSON dictionary keys must be strings."
            )

        return {
            "type": "object",
            "additionalProperties": build_schema(
                value_type
            )
        }

    # ------------------------------------------------------
    # Dataclass schema
    # ------------------------------------------------------

    if is_dataclass(expected_type):

        type_hints = get_type_hints(
            expected_type
        )

        properties = {}

        required_fields = []

        for field in fields(expected_type):

            field_name = field.name

            properties[field_name] = build_schema(
                type_hints[field_name]
            )

            required_fields.append(field_name)

        return {
            "type": "object",
            "properties": properties,
            "required": required_fields,
            "additionalProperties": False
        }

    # ------------------------------------------------------
    # Primitive schemas
    # ------------------------------------------------------

    primitive_types = {
        str: "string",
        int: "integer",
        float: "number",
        bool: "boolean"
    }

    if expected_type in primitive_types:

        return {
            "type": primitive_types[expected_type]
        }

    raise CanonicalPromptError(
        f"Unsupported schema type: {expected_type}."
    )


# ==========================================================
# I1.9.3 - ARTWORK CATALOGUE SELECTION
# ==========================================================

def build_artwork_context(
    configuration: ArtworkConfiguration
) -> dict:

    selected_evidence = {

        image_id: EVIDENCE_IMAGE_CATALOGUE[image_id]

        for image_id
        in configuration.evidence_image_ids
    }

    selected_suspects = {

        image_id: SUSPECT_IMAGE_CATALOGUE[image_id]

        for image_id
        in configuration.suspect_image_ids
    }

    return {
        "available_evidence_images": selected_evidence,

        "required_suspect_portraits": selected_suspects
    }


# ==========================================================
# VALIDATE PROMPT CONFIGURATIONS
# ==========================================================

def validate_prompt_configurations(
    narrative: NarrativeConfiguration,
    artwork: ArtworkConfiguration
) -> None:

    errors = []

    narrative_is_valid = (
        validate_narrative_configuration_integrity(
            narrative,
            errors
        )
    )

    if not narrative_is_valid:

        raise CanonicalPromptError(
            "\n".join(errors)
        )

    artwork_is_valid = (
        validate_artwork_configuration_integrity(
            artwork,
            narrative.suspect_count,
            errors
        )
    )

    if not artwork_is_valid:

        raise CanonicalPromptError(
            "\n".join(errors)
        )


# ==========================================================
# I1.9.1 - NARRATIVE GENERATION INSTRUCTIONS
# ==========================================================

def build_narrative_instructions() -> str:

    return """
You are the narrative designer of Echoes of Deception,
a detective mystery game set during the 1940s.

Your task is to construct one complete PRIVATE canonical
murder mystery.

This is not a public case file.
This is not interrogation dialogue.
This is the authoritative blueprint from which both
will be generated later.

Follow the supplied narrative configuration exactly.

Construct the mystery by determining:

1. The actual crime and its circumstances.
2. The culprit's motive, opportunity and actions.
3. The victim's background and relevant conflicts.
4. The actual chronological sequence of events.
5. Each suspect's actual whereabouts and claimed alibi.
6. Physical evidence and its genuine significance.
7. Facts necessary to establish the intended solution.
8. Plausible alternative suspicions and their resolutions.
9. How each essential fact can reach the player.

The culprit must be the suspect selected by the supplied
narrative configuration.

Do not choose a different culprit.

The assigned motive category must meaningfully determine
the culprit's motive.

The assigned investigation structure must meaningfully
shape how the mystery is investigated and solved.

The assigned setting must be central to the mystery,
not merely decorative.

Use historically plausible technology, occupations,
communication methods and social circumstances.

Write concise, specific and internally consistent
descriptions.

Keep individual narrative fields concise.

Use one or two sentences per descriptive field.

Prefer 10–30 words for individual character,
evidence and timeline descriptions where sufficient.

Keep canonical fact statements atomic and concise.

Avoid repeating the same narrative information
across multiple descriptive fields unnecessarily.

Use longer descriptions only when necessary
to establish logical consistency.

Avoid unnecessary characters, locations and events.

Do not introduce unexplained external suspects or witnesses.
""".strip()


# ==========================================================
# STRUCTURAL GENERATION RULES
# ==========================================================

def build_structural_instructions(
    narrative: NarrativeConfiguration
) -> str:

    suspect_ids = [

        f"suspect_{index}"

        for index in range(
            1,
            narrative.suspect_count + 1
        )
    ]

    evidence_ids = [

        f"clue_{index}"

        for index in range(
            1,
            REQUIRED_EVIDENCE_COUNT + 1
        )
    ]

    return f"""
STRUCTURAL REQUIREMENTS

1. ENTITY COUNTS

- Exactly {narrative.suspect_count} suspects.
- Exactly {REQUIRED_EVIDENCE_COUNT} evidence items.
- Between {MIN_TIMELINE_EVENTS} and
  {MAX_TIMELINE_EVENTS} timeline events.
- Between {MIN_CANONICAL_FACTS} and
  {MAX_CANONICAL_FACTS} canonical facts.
- Between {MIN_RED_HERRINGS} and
  {MAX_RED_HERRINGS} red herrings.
- Between {MIN_REQUIRED_SOLUTION_FACTS} and
  {MAX_REQUIRED_SOLUTION_FACTS} required solution facts.

Prefer the lower end of these ranges when sufficient
to construct a complete and logically convincing mystery.

2. IDENTIFIERS

Use these exact suspect IDs:

{format_json(suspect_ids)}

Use these exact evidence IDs:

{format_json(evidence_ids)}

Use sequential timeline identifiers:
event_001, event_002, event_003, etc.

Use sequential canonical fact identifiers:
fact_001, fact_002, fact_003, etc.

Use sequential red herring identifiers:
red_herring_001, red_herring_002, etc.

Every entity ID must be unique within its collection.

The reserved victim identifier is "{VICTIM_ID}".

All entity references must point to existing entities.

Do not duplicate references within a single reference list.

3. TIMELINE

Use exact timestamp format:

YYYY-MM-DDTHH:MM:SS

Use local time.

Arrange all events in chronological order.

Simultaneous events are permitted when logically justified.

Allowed event types:

- "{EVENT_TYPE_GENERAL}"
- "{EVENT_TYPE_DEATH}"

Exactly one event must have event_type
"{EVENT_TYPE_DEATH}".

Crime.death_event_id must reference that event.

Crime.time_of_death must match its timestamp exactly.

The death timestamp year must match the configured year.

The victim must participate in the designated death event.

The death event description must explicitly and
consistently describe the actual death.

Participants and witnesses must reference existing
suspects or "{VICTIM_ID}".

4. FACT SOURCES

Every canonical fact must have exactly one primary
source type.

Allowed source types:

- "{FACT_SOURCE_EVIDENCE}"
- "{FACT_SOURCE_SUSPECT}"
- "{FACT_SOURCE_TIMELINE}"
- "{FACT_SOURCE_VICTIM}"

Source IDs must reference the correct entity type.

For victim-sourced facts, use source_id "{VICTIM_ID}".

If a fact has a suspect as its primary source,
that suspect's knowledge_fact_ids must include the fact.

If a public fact has evidence as its primary source,
that evidence's disclosed_fact_ids must include the fact.

If a fact has a timeline event as its primary source,
that event's related_fact_ids must include the fact.

All related event and suspect identifiers must exist.

5. CHARACTERS

Victim age must be between 1 and 120.

Suspect ages must be between 18 and 120.

Use unique, believable character names.

Make every suspect relevant to the investigation.

6. DATA TYPES

Follow the supplied JSON schema exactly.

Include every required field.

Do not introduce additional fields.

Use empty lists where optional relationships do not apply.

All string values must contain meaningful nonempty text.

Do not use null values.
""".strip()


# ==========================================================
# INFORMATION DISCLOSURE INSTRUCTIONS
# ==========================================================

def build_disclosure_instructions() -> str:

    return f"""
INFORMATION DISCLOSURE RULES

Every canonical fact must have exactly one disclosure stage:

1. "{DISCLOSURE_CASE_FILE}"

Information intended to be available in the initial
public case file.

2. "{DISCLOSURE_INTERROGATION}"

Information intended to be discoverable through suspect
questioning.

3. "{DISCLOSURE_SOLUTION_ONLY}"

Private information revealed only after accusation.

PUBLIC DISCLOSURE MAPPINGS

Public disclosure assignments must be concise enough
to communicate within the corresponding case-file section.

Avoid assigning excessive independent facts
to a single suspect information section.

Keep closely related facts together where practical.

Every fact classified as "{DISCLOSURE_CASE_FILE}"
must have at least one explicit delivery route.

Valid delivery routes are:

- public_fact_disclosure.introduction_fact_ids
- public_fact_disclosure.crime_scene_fact_ids
- public_fact_disclosure.victim_background_fact_ids
- A suspect's profile_fact_ids
- A suspect's alibi_fact_ids
- A suspect's additional_details_fact_ids
- An evidence item's disclosed_fact_ids

Every existing suspect must have an entry in
public_fact_disclosure.suspect_disclosures.

Individual public section lists may be empty.

A public fact may appear in multiple public sections
if repetition is useful and appropriate.

Do not repeat a fact ID within the same list.

All public disclosure mappings must exclusively
reference facts classified as "{DISCLOSURE_CASE_FILE}".

Every evidence item must disclose at least one
public case-file fact.

Do not disclose interrogation or solution-only facts
through public evidence or public section mappings.

INTERROGATION KNOWLEDGE

The player can select only three questions per suspect,
one question in each of three interrogation rounds.

Design essential interrogation information so that
at least one feasible questioning strategy can
reveal all necessary solution and exclusion facts.

A single answer may reveal multiple closely related facts.

Do not require an unrealistic number of independent
disclosures from a single suspect.

The initial case file must provide meaningful leads
toward the necessary questioning topics.

Do not generate actual questions or answers at this stage.

Every fact classified as "{DISCLOSURE_INTERROGATION}"
must appear in at least one existing suspect's
knowledge_fact_ids.

A suspect may know information that they are reluctant
to disclose.

Do not assume that only guilty suspects conceal information.

Innocent suspects may lie about unrelated personal matters.

Do not classify ordinary nervousness as evidence of guilt.

Design interrogation facts that can reasonably be
discovered through relevant questioning.

PRIVATE INFORMATION

Do not make solution-only facts necessary for identifying
the culprit or excluding innocent suspects.

The private canonical blueprint may contain the complete
truth, but its public disclosure mappings must preserve
the intended mystery.
""".strip()


# ==========================================================
# ARTWORK INSTRUCTIONS
# ==========================================================

def build_artwork_instructions() -> str:

    return """
ARTWORK REQUIREMENTS

The supplied artwork context contains the only evidence
images available for this mystery.

Select exactly five distinct evidence image IDs.

Do not invent image identifiers.

Evidence must match the selected image's actual object,
physical appearance and environmental description.

Do not describe visible properties that contradict
the supplied artwork description.

Do not force unrelated artwork into the mystery merely
to satisfy an evidence count.

Every selected evidence item must serve a meaningful
investigative or red-herring purpose.

SUSPECT PORTRAITS

Every portrait supplied in required_suspect_portraits
must be assigned to exactly one suspect.

Do not reuse portraits.

Do not use portraits outside the supplied selection.

The portrait identifier determines the suspect's
gender and age group.

Age compatibility:

- young: 18 to 34
- middle: 35 to 59
- old: 60 to 120

Use gender values consistent with the portrait ID.

The supplied character descriptions should remain
consistent with the selected portraits.
""".strip()


# ==========================================================
# LOGICAL SOLVABILITY INSTRUCTIONS
# ==========================================================

def build_solution_instructions() -> str:

    return f"""
LOGICAL SOLVABILITY REQUIREMENTS

The mystery must have one intended culprit.

The player must be able to identify that culprit through
evidence and reasonably discoverable interrogation facts.

Do not rely solely on motive.

Do not rely solely on access or opportunity.

Do not rely solely on a suspect's emotional behavior,
a confession, or information hidden until the solution.

Build a combined reasoning chain using multiple
independent facts.

The required facts must collectively support the
intended conclusion.

At least one required solution fact must be classified
as "{DISCLOSURE_INTERROGATION}".

Prefer distributing essential facts across both
the public case file and interrogation.

Do not put the complete answer directly into the
initial case file.

The public case file should nevertheless provide
enough investigative direction for a competent player
to identify useful questioning topics.

REQUIRED AND SUPPORTING FACTS

Required facts must be discoverable before accusation.

Supporting facts may provide additional explanation,
including private post-accusation details.

A private supporting fact must never be necessary
to establish the intended conclusion.

Required and supporting fact collections must not overlap.

SUSPECT EXCLUSION

The combined discoverable facts must distinguish
the intended culprit from every innocent suspect.

Do not leave an equally plausible alternative culprit
consistent with the available evidence.

Do not treat the absence of evidence against a suspect
as sufficient proof of innocence.

The player must have a positive evidential basis
for identifying the intended culprit.

Every innocent suspect must have at least one
discoverable exclusion fact.

The suspect_exclusion_facts dictionary must contain
exactly the innocent suspect IDs.

Never include the culprit in this dictionary.

An exclusion fact must meaningfully weaken or eliminate
an alternative explanation of the crime.

A merely unrelated fact is not sufficient.

RED HERRINGS

Every red herring must reference an innocent suspect.

Each red herring must contain at least one misleading
fact and at least one resolving fact.

Both kinds of facts must be discoverable before accusation.

Misleading and resolving fact collections must not overlap.

A misleading fact should create a plausible suspicion
through incomplete context or interpretation.

Do not make canonical facts themselves false.

If representing a false statement, explicitly establish
the truth that a person made that statement, rather than
asserting that the statement's contents are true.

For example:

Valid fact:
The manager claimed to have remained in the theatre wings.

Invalid canonical fact:
The manager remained in the theatre wings.

The second statement is invalid if the actual timeline
establishes that the manager was elsewhere.

REASONING CHAIN

Provide a concise, ordered reasoning chain explaining how
the required facts support the intended culprit and how
the competing suspects are excluded.

Ensure that every conclusion is supported by information
available to the player before accusation.

The final explanation must remain consistent with the
actual timeline, crime, evidence and suspect knowledge.
""".strip()


# ==========================================================
# COMPLETE CANONICAL PROMPT
# ==========================================================

def build_canonical_prompt(
    narrative: NarrativeConfiguration,
    artwork: ArtworkConfiguration
) -> str:

    # Reject malformed configurations before prompt generation.
    validate_prompt_configurations(
        narrative,
        artwork
    )

    # Generate schema directly from the canonical dataclasses.
    schema = build_schema(
        CanonicalMystery
    )

    # Serialize the selected narrative configuration.
    narrative_context = asdict(
        narrative
    )

    # Include only the selected artwork.
    artwork_context = build_artwork_context(
        artwork
    )

    sections = [

        "CANONICAL MYSTERY GENERATION",

        build_narrative_instructions(),

        "NARRATIVE CONFIGURATION\n\n"
        + format_json(narrative_context),

        build_structural_instructions(narrative),

        build_disclosure_instructions(),

        build_artwork_instructions(),

        "SELECTED ARTWORK CONTEXT\n\n"
        + format_json(artwork_context),

        build_solution_instructions(),

        "REQUIRED JSON SCHEMA\n\n"
        + format_json(schema),

        """
FINAL OUTPUT REQUIREMENTS

Return exactly one valid JSON object matching the schema.

Return the complete canonical mystery.

Do not return markdown fences.

Do not return explanatory commentary.

Do not return multiple candidate mysteries.

Do not omit fields.

Do not include additional fields.

Before responding, check entity references, death event
identity, public disclosure coverage, suspect knowledge,
red herring resolution and required solution facts.

The entire canonical response is private.
""".strip()
    ]

    return "\n\n".join(sections)
