
from dataclasses import asdict

from .narrative_draft import NarrativeDraft

from .diversity import NarrativeConfiguration

from .artwork import ArtworkConfiguration

from .suspect_configuration import (
    SuspectConfiguration
)

from .canonical_prompt import (
    CanonicalPromptError,
    build_schema,
    format_json
)

from .canonical_validator import (
    validate_narrative_configuration_integrity,
    validate_artwork_configuration_integrity
)

from .suspect_configuration import (
    get_portrait_demographics,
    AGE_GROUP_RANGES
)


# ==========================================================
# CONFIGURATION VALIDATION
# ==========================================================

def validate_narrative_prompt_inputs(
    configuration: NarrativeConfiguration,
    artwork: ArtworkConfiguration,
    suspects: tuple[SuspectConfiguration, ...]
) -> None:

    errors = []

    if not validate_narrative_configuration_integrity(
        configuration,
        errors
    ):

        raise CanonicalPromptError(
            "\n".join(errors)
        )

    if not validate_artwork_configuration_integrity(
        artwork,
        configuration.suspect_count,
        errors
    ):

        raise CanonicalPromptError(
            "\n".join(errors)
        )

    if not isinstance(suspects, tuple):

        raise CanonicalPromptError(
            "Suspect configurations must be a tuple."
        )

    if len(suspects) != configuration.suspect_count:

        raise CanonicalPromptError(
            "Incorrect suspect configuration count."
        )

    for index, suspect in enumerate(
        suspects,
        start=1
    ):

        if not isinstance(
            suspect,
            SuspectConfiguration
        ):

            raise CanonicalPromptError(
                "Invalid suspect configuration."
            )

        expected_id = f"suspect_{index}"

        if suspect.id != expected_id:

            raise CanonicalPromptError(
                f"Expected suspect ID {expected_id}."
            )

        expected_portrait = (
            artwork.suspect_image_ids[index - 1]
        )

        if suspect.image_id != expected_portrait:

            raise CanonicalPromptError(
                f"{suspect.id}: Portrait mismatch."
            )

        gender, age_group = get_portrait_demographics(
            suspect.image_id
        )

        if suspect.gender != gender:

            raise CanonicalPromptError(
                f"{suspect.id}: Gender mismatch."
            )

        if suspect.age_group != age_group:

            raise CanonicalPromptError(
                f"{suspect.id}: Age group mismatch."
            )

        minimum_age, maximum_age = (
            AGE_GROUP_RANGES[age_group]
        )

        if (
            type(suspect.age) is not int
            or not minimum_age
            <= suspect.age
            <= maximum_age
        ):

            raise CanonicalPromptError(
                f"{suspect.id}: Invalid age."
            )


# ==========================================================
# CORE GENERATION RESPONSIBILITY
# ==========================================================

def build_role_instructions() -> str:

    return """
You are designing the private narrative foundation
of a historically grounded detective game.

Create a coherent murder mystery with exactly one
logically justified culprit.

This is the first stage of a multi-stage generation
pipeline.

Your responsibility is narrative design, chronology,
character relationships, motive, and logical deduction.

Do not generate evidence objects, canonical fact IDs,
public disclosure mappings, interrogation questions,
suspect knowledge lists, or final player-facing prose.

A subsequent generation stage will design concrete
evidence and discoverable facts from this foundation.

Prioritize logical consistency over dramatic complexity.
""".strip()


# ==========================================================
# HISTORICAL ACCURACY
# ==========================================================

def build_historical_instructions(
    configuration: NarrativeConfiguration
) -> str:

    return f"""
HISTORICAL ACCURACY

The mystery takes place in {configuration.year}.

Use locations, occupations, social circumstances,
communications, forensic methods and technology
appropriate to the chosen year and geographical setting.

Do not use modern CCTV footage, digital security logs,
mobile phones, computers, GPS tracking, DNA profiling,
digital timestamps or modern electronic surveillance.

Prefer historically plausible sources of verification:
witness observations, paper records, letters,
photographs, physical objects, mechanical clocks,
telephone records where appropriate, and established
period-appropriate forensic techniques.

Do not introduce technology merely to make the
culprit easier to identify.
""".strip()


# ==========================================================
# CRIME AND CHARACTER CONSISTENCY
# ==========================================================

def build_narrative_instructions() -> str:

    return """
CRIME AND CHARACTER CONSISTENCY

Follow the supplied narrative configuration exactly.

The supplied culprit ID is authoritative and must
remain the actual murderer.

Establish one clear causal chain connecting the
culprit's motive, opportunity, actions and the death.

Clearly establish who performed each relevant action,
who knew about it, and why it matters.

For blackmail, explicitly establish who threatens whom,
what information is being withheld, what is demanded,
and why the murder occurs.

For other motives, establish an equally clear
direction of conflict and causal explanation.

Do not reverse relationships or motives between
character descriptions, timeline events and the solution.

Distinguish claimed alibis from actual whereabouts.

False claims must remain explicitly identifiable as
claims rather than objective narrative facts.

Use the supplied suspect demographics when designing
names, occupations, relationships and behaviour.

Do not output suspect ages, genders, portrait IDs
or age groups in the narrative suspect objects.

Give innocent suspects believable reasons for
appearing suspicious without making them equally
plausible perpetrators after the complete deduction.
""".strip()


# ==========================================================
# TIMELINE INSTRUCTIONS
# ==========================================================


def build_timeline_instructions() -> str:

    return """
TIMELINE REQUIREMENTS

Generate between 5 and 12 chronological timeline events.

Event identifiers must use exactly three numeric digits.

Valid sequence:

event_001, event_002, event_003,
event_004, event_005, event_006,
event_007, event_008, event_009,
event_010, event_011, event_012.

Never generate event_0010, event_0011 or event_0012.

Use consecutive identifiers without gaps or duplicates.

CHARACTER IDENTIFIERS

The victim has the reserved character ID "victim".

Suspects must be referenced exclusively using their
configured suspect IDs.

Use these identifiers in participant_ids and witness_ids.

Do not use character names as identifiers.

Include the victim whenever the victim directly
participates in an event.

DEATH EVENT

Exactly one event must have event_type "death".

All other events must have event_type "general".

The death event MUST include "victim" in participant_ids.

Never leave the death event participant_ids empty.

Include other characters only if they genuinely
participated in that event.

Do not list an absent culprit as a participant merely
because the culprit caused the death indirectly.

TIMESTAMP REQUIREMENTS

Every timestamp must use YYYY-MM-DDTHH:MM:SS format
and match the configured historical year.

The crime time_of_death must match the death event
timestamp exactly.

CHRONOLOGICAL CONSISTENCY

The timeline represents the objective sequence of events,
not necessarily what the player initially knows.

The actual murderer must have a coherent opportunity
to commit the crime.

Do not place characters in incompatible locations
at the same time.

Distinguish direct observation from hearing an event,
discovering its aftermath or learning about it later.

Account for relevant preparation, movement, the murder,
and any subsequent concealment or staging.

Any alibi used to exclude a suspect must cover the
actual opportunity to perform the incriminating action,
not merely the moment of death.

For indirect methods of murder, distinguish the time
of the causal action from the time of death.

Do not introduce physical events whose chronology
contradicts their claimed significance.

Before returning the narrative, verify every event ID,
timestamp and character reference.
""".strip()



# ==========================================================
# LOGICAL SOLUTION DESIGN
# ==========================================================


def build_solution_instructions() -> str:

    return """
LOGICAL SOLUTION REQUIREMENTS

Design a mystery that can be solved through evidence
and deduction, not guessing, emotional behaviour,
motive alone or confession alone.

The configured culprit must be uniquely identifiable
through information the player can discover.

DECISIVE OBSERVATIONS

Establish between 3 and 6 distinct decisive observations.

Each decisive observation must describe concrete,
verifiable information that a later stage could
communicate through physical evidence, public case
information or suspect interrogation.

Collectively, these observations must connect the
culprit to the actual crime.

At least one indispensable observation must be
discoverable through questioning a suspect.

Establish who could communicate that information
and how they legitimately acquired it.

Do not require the player to know the private solution
before interpreting the decisive observations.

OPPORTUNITY WINDOW

Every critical opportunity window used in the
deduction must itself be established through
discoverable observations.

Distinguish the time of the incriminating action
from the time of its consequences.

Knowing when the victim died does not automatically
establish when the causal action occurred.

Do not assume that an incriminating action occurred
shortly before death merely because the private
narrative states that it did.

When excluding a suspect through an alibi, establish
why an earlier or alternative opportunity was
not possible.

The opportunity window must follow from information
available to the investigator, not privileged
knowledge of the actual crime sequence.

OBSERVATION ACCURACY

Do not strengthen or exaggerate observations when
converting them into the final deduction.

Distinguish:

- Approaching a location.
- Entering a location.
- Accessing an object.
- Handling an object.
- Performing an incriminating action.

These observations are not interchangeable.

A witness seeing someone approach a room does not
establish that the person entered the room.

Access to an object does not prove that the object
was handled or used in the crime.

Physical records establish only what those records
can legitimately verify.

For example, a telephone call record may establish
that a call occurred, but does not necessarily prove
continuous physical presence at a particular location.

Do not convert suspicion into established fact.

INNOCENT SUSPECT EXCLUSIONS

Every innocent suspect must have a separate
exclusion entry.

Each exclusion must contain:

- A believable suspicious circumstance.
- A coherent innocent explanation.
- Positive, discoverable and verifiable information
  establishing why that suspect is not responsible.

An exclusion must remain valid when considering the
complete plausible opportunity window.

Absence of fingerprints, lack of apparent motive,
nervousness and unverified alibi claims are not
sufficient exclusion arguments by themselves.

Evidence incriminating the culprit does not
automatically establish another suspect's innocence.

ALTERNATIVE CULPRIT CHECK

Before finalizing the mystery, consider each innocent
suspect as a hypothetical alternative culprit.

Ask whether that suspect could have committed the
crime while remaining compatible with every
discoverable observation.

If an innocent suspect remains a plausible alternative
culprit, revise the narrative or its decisive observations.

Do not dismiss an alternative merely because the
private narrative identifies someone else as guilty.

The observable information must establish the
distinction.

REASONING CHAIN

The reasoning chain must explain how the decisive
observations combine to establish one unique culprit.

Each important conclusion must follow from previously
established discoverable information.

Do not introduce new evidence, witnesses or assumptions
only in the final reasoning chain.

The private explanation may contain additional details,
but those details must not be necessary to establish
the culprit's identity.

Avoid circular reasoning.

Do not use the private crime sequence as proof of
the private crime sequence.

Prefer a simple mystery with strong logical proof
over a complicated mystery with weak deductions.
""".strip()


def build_evidence_feasibility_instructions() -> str:

    return """
EVIDENCE FEASIBILITY

A later generation stage will construct exactly
five physical evidence items.

The available evidence artwork categories are:

- Knife
- Firearm
- Broken glass
- Bloodstain
- Footprint
- Fingerprint
- Letter
- Cigarette
- Medicine bottle
- Jewellery
- Key
- Pocket watch
- Drink
- Fabric piece

Design a narrative that can be meaningfully
investigated using these categories.

Not every decisive observation must be represented
by physical evidence.

Public information and legitimate suspect testimony
may communicate additional observations.

Do not make the entire deduction depend on a physical
object that cannot reasonably be represented using
the available artwork.

Do not force unrelated evidence into the mystery
merely to use a particular artwork category.

Ensure there is enough meaningful physical evidence
potential to support five investigation items.

Do not generate evidence objects or image IDs
during this narrative stage.
""".strip()


# ==========================================================
# DOWNSTREAM GAMEPLAY COMPATIBILITY
# ==========================================================

def build_gameplay_instructions() -> str:

    return """
DOWNSTREAM GAMEPLAY REQUIREMENTS

The player will initially receive a public case file
containing exactly five physical evidence items,
victim information and suspect profiles.

The player will then interrogate every suspect.

Each suspect will have three rounds of questioning,
with three available questions per round.

The player may select only one question in each round.

Design a narrative whose decisive information can
reasonably be discovered within these restrictions.

The initial case information should be capable of
providing meaningful leads for competent questioning.

Do not require a player to know the private solution
before identifying useful questions.

Not every question needs to reveal decisive information,
but at least one reasonably discoverable investigation
strategy must establish a unique culprit.

Do not generate interrogation dialogue in this stage.
""".strip()


# ==========================================================
# OUTPUT INSTRUCTIONS
# ==========================================================


def build_output_instructions() -> str:

    return """
OUTPUT REQUIREMENTS

Return exactly one valid JSON object matching the
provided schema.

Every required field must be present.

Do not add fields that are absent from the schema.

Use correct JSON data types.

Integer fields must contain JSON integers,
not strings.

Use concise but sufficiently informative descriptions.

Generally prefer 1-2 sentences per descriptive field.

Avoid unnecessary repetition.

FINAL VERIFICATION

Before finalizing the response, verify:

1. The configured culprit is the actual murderer.

2. Motive direction is consistent throughout.

3. Character identities match the supplied configuration.

4. Timeline event IDs use exactly three numeric digits
   and are consecutive.

5. Exactly one death event exists.

6. The death event contains "victim" in participant_ids.

7. The death timestamp matches the crime time_of_death.

8. All events are chronologically compatible.

9. Every critical opportunity window is established
   through discoverable observations.

10. Innocent exclusions cover all relevant plausible
    opportunities to commit the crime.

11. Witness observations are not exaggerated.

12. The decisive deduction does not depend on
    inaccessible private knowledge.

13. No innocent suspect remains a logically compatible
    alternative culprit after all decisive observations
    are discovered.

14. Technology and investigative methods fit the year.

15. The mystery supports meaningful investigation
    using the available evidence categories.

Correct any identified inconsistency before
returning the final JSON object.

Return JSON only, without Markdown or commentary.
""".strip()



# ==========================================================
# MAIN PROMPT BUILDER
# ==========================================================

def build_narrative_prompt(

    configuration: NarrativeConfiguration,

    artwork: ArtworkConfiguration,

    suspects: tuple[SuspectConfiguration, ...]

) -> str:

    validate_narrative_prompt_inputs(

        configuration,

        artwork,

        suspects
    )

    narrative_context = asdict(
        configuration
    )

    # Image IDs and age groups are unnecessary
    # for narrative generation.

    suspect_context = [

        {

            "id": suspect.id,

            "age": suspect.age,

            "gender": suspect.gender
        }

        for suspect in suspects
    ]

    schema = build_schema(
        NarrativeDraft
    )

    sections = [

        "NARRATIVE FOUNDATION GENERATION",

        build_role_instructions(),

        (
            "NARRATIVE CONFIGURATION\n\n"
            + format_json(narrative_context)
        ),

        (
            "FIXED SUSPECT DEMOGRAPHICS\n\n"
            + format_json(suspect_context)
        ),

        build_historical_instructions(
            configuration
        ),

        build_narrative_instructions(),

        build_timeline_instructions(),

        build_solution_instructions(),

        build_evidence_feasibility_instructions(),

        build_gameplay_instructions(),

        (
            "REQUIRED JSON SCHEMA\n\n"
            + format_json(schema)
        ),

        build_output_instructions()
    ]

    return "\n\n".join(sections)
