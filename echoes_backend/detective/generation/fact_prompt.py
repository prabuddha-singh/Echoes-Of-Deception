
from dataclasses import asdict

from .fact_draft import InvestigationFactDraft

from .narrative_draft import NarrativeDraft

from .diversity import NarrativeConfiguration

from .artwork import ArtworkConfiguration

from .suspect_configuration import (
    SuspectConfiguration
)

from .narrative_draft_validator import (
    validate_narrative_draft
)

from .narrative_prompt import (
    validate_narrative_prompt_inputs
)

from .canonical_prompt import (
    CanonicalPromptError,
    build_schema,
    format_json
)

from ..imageCatalogue import (
    EVIDENCE_IMAGE_CATALOGUE
)


# ==========================================================
# INPUT VALIDATION
# ==========================================================

def validate_fact_prompt_inputs(

    narrative: NarrativeDraft,

    configuration: NarrativeConfiguration,

    artwork: ArtworkConfiguration,

    suspects: tuple[SuspectConfiguration, ...]

) -> None:

    validate_narrative_prompt_inputs(

        configuration,

        artwork,

        suspects
    )

    validation = validate_narrative_draft(

        narrative,

        configuration
    )

    if not validation.is_valid:

        raise CanonicalPromptError(
            "\n".join(validation.errors)
        )


# ==========================================================
# ARTWORK CONTEXT
# ==========================================================

def build_evidence_artwork_context(
    artwork: ArtworkConfiguration
) -> dict:

    return {

        image_id: EVIDENCE_IMAGE_CATALOGUE[image_id]

        for image_id in artwork.evidence_image_ids
    }


# ==========================================================
# GENERATION ROLE
# ==========================================================

def build_fact_role_instructions() -> str:

    return """
INVESTIGATION DESIGN RESPONSIBILITY

You are designing the discoverable information of
a historically grounded detective mystery.

A validated private narrative foundation has already
been supplied.

Treat that narrative as authoritative.

Your responsibility is to translate its crime,
chronology, character relationships and logical
deduction into physical evidence, canonical facts,
suspect knowledge and disclosure relationships.

Do not rewrite the crime, culprit, motive, character
identities, actual whereabouts or established timeline.

You may introduce compatible investigative details
only when they do not contradict established events
or materially change the original solution.

If an observation cannot be represented by available
physical evidence, use a legitimate witness account
or public information where appropriate.

Do not invent another murder sequence or alternate
private solution.
""".strip()


# ==========================================================
# HISTORICAL CONSISTENCY
# ==========================================================

def build_historical_fact_instructions(
    configuration: NarrativeConfiguration
) -> str:

    return f"""
HISTORICAL CONSISTENCY

The investigation takes place in {configuration.year}.

All evidence objects, investigative techniques,
communications and sources of verification must be
appropriate to the configured year and setting.

Do not introduce modern CCTV, digital surveillance,
DNA profiling, GPS records, computers or other
anachronistic investigative technology.

Do not attempt to repair historical or logical
contradictions by inventing unsupported technology.

Preserve the chronology established by the
authoritative narrative.
""".strip()


# ==========================================================
# EVIDENCE REQUIREMENTS
# ==========================================================

def build_evidence_instructions() -> str:

    return """
PHYSICAL EVIDENCE REQUIREMENTS

Generate exactly five physical evidence items.

Use sequential evidence IDs:

clue_1, clue_2, clue_3, clue_4, clue_5.

Select five distinct image IDs exclusively from
the supplied evidence artwork catalogue.

Each evidence object must accurately reflect the
selected image's physical appearance and environment.

Do not change the depicted object into a different
object merely to fit the narrative.

Evidence descriptions, origins, locations and
significance must remain compatible with the
authoritative narrative.

Every evidence item must disclose at least one
useful public case-file fact.

Not every evidence item needs to directly incriminate
the culprit.

Evidence may establish chronology, clarify
relationships, expose contradictions or resolve
legitimate suspicion.

Do not treat ownership, proximity, fingerprints or
object damage as definitive proof of guilt unless the
necessary logical connection has been established.

Do not generate disclosed_fact_ids.

Python will derive these relationships from the
public disclosure destinations of individual facts.
""".strip()


# ==========================================================
# CANONICAL FACT REQUIREMENTS
# ==========================================================

def build_canonical_fact_instructions() -> str:

    return """
CANONICAL FACT REQUIREMENTS

Generate between 12 and 25 distinct canonical facts.

Prefer the lower end of this range when sufficient
to establish a complete and solvable mystery.

Use sequential fact IDs beginning with fact_001.

Every fact should express one concise, meaningful
piece of information.

Avoid duplicate statements and unnecessary repetition.

Each fact must have exactly one declared source.

Valid source types and corresponding IDs:

- evidence: an existing clue ID.
- suspect: an existing suspect ID.
- timeline: an existing event ID.
- victim: the literal ID victim.

Do not create source IDs that are absent from the
narrative or evidence draft.

Distinguish objective observations from claims,
testimony, suspicions and deductions.

If a suspect lies, the canonical fact must establish
that the suspect made the claim, rather than treating
the claim itself as objective truth.

Do not turn unsupported conclusions into facts.

Use related_event_ids and related_suspect_ids only
for legitimate narrative relationships.

Do not invent timeline events.

Python will construct reciprocal timeline references
from explicit event relationships and timeline sources.
""".strip()


# ==========================================================
# SUSPECT KNOWLEDGE
# ==========================================================

def build_knowledge_instructions() -> str:

    return """
SUSPECT KNOWLEDGE REQUIREMENTS

Every fact must explicitly declare
known_by_suspect_ids.

Use only existing suspect IDs.

An empty list is permitted when no suspect
needs to know the fact.

Every interrogation-stage fact must be known
by at least one suspect.

Every suspect-source fact must be known
by its declared source suspect.

A suspect being mentioned in a fact does not
automatically mean that the suspect knows it.

Assign knowledge only when the suspect could
legitimately have acquired that information.

For forensic findings, records or external
observations, do not arbitrarily assign knowledge
to suspects who could not reasonably access them.

Do not independently generate suspect knowledge lists.

Python will derive knowledge_fact_ids from the
authoritative known_by_suspect_ids declarations.
""".strip()


# ==========================================================
# DISCLOSURE REQUIREMENTS
# ==========================================================

def build_disclosure_instructions() -> str:

    return """
DISCLOSURE REQUIREMENTS

Each fact must have exactly one disclosure_stage.

Valid stages:

case_file:
Available in the initial public case file.

interrogation:
Available only through questioning a suspect.

solution_only:
Private information reserved for the final reveal.

Every case_file fact must have at least one valid
public_destinations entry.

Interrogation and solution_only facts must have
an empty public_destinations list.

Valid public destination sections and target IDs:

introduction:
target_id = case_file

crime_scene:
target_id = case_file

victim_background:
target_id = victim

suspect_profile:
target_id = an existing suspect ID

suspect_alibi:
target_id = an existing suspect ID

suspect_additional_details:
target_id = an existing suspect ID

evidence:
target_id = an existing clue ID

A case_file fact whose source is evidence must
include its own source evidence as a destination.

Each evidence item must receive at least one
public fact through an evidence destination.

A fact may have multiple legitimate public
destinations, but do not duplicate destinations.

Keep the initial case file informative enough
to guide competent questioning without revealing
the complete solution.

Do not overload individual public UI sections
with unnecessary facts.

Do not generate a separate public_fact_disclosure
object.

Python will construct all reciprocal disclosure
relationships from these declarations.
""".strip()


# ==========================================================
# RED HERRING REQUIREMENTS
# ==========================================================

def build_red_herring_instructions() -> str:

    return """
RED HERRING REQUIREMENTS

Generate between 1 and 3 meaningful red herrings.

Use sequential IDs beginning with red_herring_001.

Every red herring must concern an innocent suspect.

Base suspicious circumstances and innocent
explanations on the authoritative narrative.

Every red herring must reference at least one
misleading fact and one resolving fact.

All misleading and resolving facts must be
discoverable before accusation.

The misleading and resolving fact lists must
not overlap.

Resolving facts must genuinely explain why
the suspicious circumstance is misleading.

Evidence against the actual culprit does not
automatically resolve suspicion against someone else.

Do not use inaccessible private information
to resolve a red herring.
""".strip()


# ==========================================================
# SOLUTION MAPPING
# ==========================================================

def build_solution_mapping_instructions() -> str:

    return """
SOLUTION FACT MAPPING REQUIREMENTS

Preserve the logical deduction established by
the authoritative narrative.

Generate between 3 and 6 unique required fact IDs.

Every required fact must be discoverable before
accusation.

At least one required fact must come from
interrogation.

Supporting facts must reference existing facts.

Supporting facts may include private solution-only
details, but the decisive deduction must not
depend on inaccessible information.

Required and supporting fact lists must not overlap.

Provide suspect_exclusion_facts for exactly
every innocent suspect.

Do not include the configured culprit.

Every innocent suspect must have at least one
discoverable exclusion fact.

These exclusion facts must substantiate the
verifiable exclusion established in the narrative.

Absence of fingerprints, lack of motive and
unverified alibis are not sufficient by themselves.

The decisive_observation_fact_ids field must
contain one list for each decisive observation
in the authoritative narrative, preserving its order.

Every observation mapping must contain at least
one required fact ID.

Every mapped fact must be a required fact.

The union of all observation mappings must equal
the complete set of required facts.

Do not assign an unrelated fact to an observation
merely to satisfy the required mapping count.

Every mapped fact must genuinely substantiate
its corresponding observation.
""".strip()


# ==========================================================
# GAMEPLAY REQUIREMENTS
# ==========================================================

def build_investigation_gameplay_instructions() -> str:

    return """
GAMEPLAY REQUIREMENTS

The player begins with the public case file.

The player may interrogate each suspect through
three rounds of questioning, selecting one of
three predetermined questions per round.

Design interrogation knowledge so that at least
one reasonably discoverable questioning strategy
can reveal all information necessary to identify
the unique culprit.

Important related facts may be communicated
together in a single future answer where natural.

The initial public facts must provide meaningful
leads for finding decisive interrogation information.

Do not require knowledge of the private solution
to discover the necessary questions.

Do not generate interrogation questions or answers
at this stage.

Do not use emotional behaviour as definitive
evidence of guilt.
""".strip()


# ==========================================================
# OUTPUT REQUIREMENTS
# ==========================================================

def build_fact_output_instructions() -> str:

    return """
OUTPUT REQUIREMENTS

Return exactly one valid JSON object matching
the supplied schema.

Include every required field.

Do not introduce fields absent from the schema.

Use correct JSON types.

Use concise descriptions and atomic fact statements.

Before finalizing, verify:

1. The authoritative narrative has not been changed.
2. Exactly five distinct evidence images are used.
3. Every source ID and reference exists.
4. Every interrogation fact has a legitimate knower.
5. Every public fact has a valid destination.
6. Non-public facts have no public destinations.
7. Every evidence item discloses a public fact.
8. Every required fact is discoverable.
9. Every innocent suspect has a supported exclusion.
10. Every decisive observation is properly mapped.
11. Red-herring resolutions are discoverable.
12. Historical and chronological consistency is preserved.

Return JSON only, without Markdown or commentary.
""".strip()


# ==========================================================
# MAIN FACT PROMPT BUILDER
# ==========================================================

def build_fact_prompt(

    narrative: NarrativeDraft,

    configuration: NarrativeConfiguration,

    artwork: ArtworkConfiguration,

    suspects: tuple[SuspectConfiguration, ...]

) -> str:

    validate_fact_prompt_inputs(

        narrative,

        configuration,

        artwork,

        suspects
    )

    suspect_context = [

        {

            "id": suspect.id,

            "age": suspect.age,

            "gender": suspect.gender
        }

        for suspect in suspects
    ]

    artwork_context = (
        build_evidence_artwork_context(
            artwork
        )
    )

    schema = build_schema(
        InvestigationFactDraft
    )

    sections = [

        "INVESTIGATION FACT GENERATION",

        build_fact_role_instructions(),

        (
            "NARRATIVE CONFIGURATION\n\n"
            + format_json(asdict(configuration))
        ),

        (
            "FIXED SUSPECT DEMOGRAPHICS\n\n"
            + format_json(suspect_context)
        ),

        (
            "AUTHORITATIVE NARRATIVE FOUNDATION\n\n"
            + format_json(narrative.to_dict())
        ),

        (
            "AVAILABLE EVIDENCE ARTWORK\n\n"
            + format_json(artwork_context)
        ),

        build_historical_fact_instructions(
            configuration
        ),

        build_evidence_instructions(),

        build_canonical_fact_instructions(),

        build_knowledge_instructions(),

        build_disclosure_instructions(),

        build_red_herring_instructions(),

        build_solution_mapping_instructions(),

        build_investigation_gameplay_instructions(),

        (
            "REQUIRED JSON SCHEMA\n\n"
            + format_json(schema)
        ),

        build_fact_output_instructions()
    ]

    return "\n\n".join(sections)
