
import json
import logging

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.views.decorators.http import require_GET
from dotenv import load_dotenv
from uuid import UUID

from .models import Case
from .caseConstraints import(
    MIN_SUSPECTS,
    MAX_SUSPECTS,
    EVIDENCE_COUNT,
    EVIDENCE_IMAGE_IDS,
    SUSPECT_IMAGE_IDS,
    VICTIM_IMAGE_IDS,
    PUBLIC_VICTIM_FIELDS,
    PUBLIC_SUSPECT_FIELDS,
    PUBLIC_CLUE_FIELDS,
)

from .ai_provider import (
    get_provider_name,
    create_llm,
    ProviderConfigurationError,
)

from .imageCatalogue import (
    EVIDENCE_IMAGE_CATALOGUE,
    SUSPECT_IMAGE_CATALOGUE,
    VICTIM_IMAGE_ID,
)

load_dotenv()

logger = logging.getLogger(__name__)


def health_check(request):
    return JsonResponse({
        "status": "ok",
        "message": "Echoes of Deception backend is running",
    })


def extract_response_text(response):
    """Extract text safely from a LangChain AIMessage."""
    content = response.content

    if isinstance(content, str):
        return content.strip()

    if isinstance(content, list):
        text_parts = []

        for block in content:
            if isinstance(block, dict):
                if (
                    block.get("type") == "text"
                    and isinstance(block.get("text"), str)
                ):
                    text_parts.append(block["text"])

        return "".join(text_parts).strip()

    return ""

def validate_text_fields(data, fields, context):
    for field in fields:
        value = data.get(field)

        if not isinstance(value, str) or not value.strip():
            raise ValueError(
                f"{context} is missing a valid {field}."
            )

def validate_case(data):
    """Validate the generated case before saving it."""

    if not isinstance(data, dict):
        raise ValueError(
            "The generated case must be a JSON object."
        )

    required_fields = {
        "title",
        "introduction",
        "crime_scene_description",
        "victim",
        "suspects",
        "clues",
        "solution",
    }
    missing_fields = required_fields - data.keys()
    if not required_fields.issubset(data):
        
        raise ValueError(
            "The generated case is missing required fields: "+" ,".join(sorted(missing_fields))
        )

    # General case information

    validate_text_fields(
        data,
        ("title", "introduction", "crime_scene_description"),
        "Case"
    )

    if len(data["title"]) > 255:
        raise ValueError("Case title exceeds 255 characters.")

    victim = data["victim"]
    suspects = data["suspects"]
    clues = data["clues"]
    solution = data["solution"]

    # Victim validation

    if not isinstance(victim, dict):
        raise ValueError("Invalid victim data.")

    validate_text_fields(
        victim,
        ("name", "profile", "image_id"),
        "Victim"
    )

    if victim["image_id"] not in VICTIM_IMAGE_IDS:
        raise ValueError("Invalid victim image ID.")

    # Suspect count validation

    if (
        not isinstance(suspects, list)
        or not MIN_SUSPECTS <= len(suspects) <= MAX_SUSPECTS
    ):
        raise ValueError(
            f"The case must contain between "
            f"{MIN_SUSPECTS} and {MAX_SUSPECTS} suspects."
        )

    # Evidence count validation

    if (
        not isinstance(clues, list)
        or len(clues) != EVIDENCE_COUNT
    ):
        raise ValueError(
            f"The case must contain exactly "
            f"{EVIDENCE_COUNT} clues."
        )

    # Suspect validation

    suspect_ids = set()
    suspect_image_ids = set()

    for suspect in suspects:

        if not isinstance(suspect, dict):
            raise ValueError("Invalid suspect entry.")

        validate_text_fields(
            suspect,
            ("id", "name", "profile", "alibi", "image_id"),
            "Suspect"
        )

        if suspect["id"] in suspect_ids:
            raise ValueError("Suspect IDs must be unique.")

        suspect_ids.add(suspect["id"])

        image_id = suspect["image_id"]

        if image_id not in SUSPECT_IMAGE_IDS:
            raise ValueError("Invalid suspect image ID.")

        if image_id in suspect_image_ids:
            raise ValueError(
                "Suspect portraits must be unique."
            )

        suspect_image_ids.add(image_id)

    # Evidence validation

    clue_ids = set()
    evidence_image_ids = set()

    for clue in clues:

        if not isinstance(clue, dict):
            raise ValueError("Invalid clue entry.")

        validate_text_fields(
            clue,
            (
                "id",
                "name",
                "description",
                "location",
                "observation",
                "relevance",
                "image_id",
            ),
            "Clue"
        )

        if clue["id"] in clue_ids:
            raise ValueError("Clue IDs must be unique.")

        clue_ids.add(clue["id"])
        
        image_id = clue["image_id"]
        
        if image_id not in EVIDENCE_IMAGE_IDS:
            raise ValueError("Invalid evidence image ID.")
        
        if image_id in evidence_image_ids:
            raise ValueError("Evidence image must be unique.")
        
        evidence_image_ids.add(image_id)

    # Private solution validation

    if not isinstance(solution, dict):
        raise ValueError(
            "The solution must be a JSON object."
        )

    validate_text_fields(
        solution,
        ("culprit_id", "explanation"),
        "Solution"
    )

    culprit_id = solution["culprit_id"]

    if culprit_id not in suspect_ids:
        raise ValueError(
            "The solution references an unknown culprit."
        )

    evidence_ids = solution.get("evidence_ids")

    if not isinstance(evidence_ids, list) or not evidence_ids:
        raise ValueError(
            "The solution needs supporting evidence IDs."
        )

    if not all(
        isinstance(evidence_id, str)
        and evidence_id in clue_ids
        for evidence_id in evidence_ids
    ):
        raise ValueError(
            "The solution references an unknown clue."
        )

    if len(set(evidence_ids)) != len(evidence_ids):
        raise ValueError(
            "Supporting evidence IDs must be unique."
        )

    return data

def filter_public_fields(data, allowed_fields):
    """Return only approved public string fields."""

    if not isinstance(data, dict):
        return {}

    return {
        field: data[field]
        for field in allowed_fields
        if field in data
        and isinstance(data[field], str)
    }
    
def build_public_data(data):
    """Construct a safe public case payload."""

    if not isinstance(data, dict):
        data = {}

    victim = data.get("victim")
    suspects = data.get("suspects", [])
    clues = data.get("clues", [])

    return {
        "victim": (
            filter_public_fields(
                victim,
                PUBLIC_VICTIM_FIELDS
            )
            if isinstance(victim, dict)
            else None
        ),

        "suspects": [
            filter_public_fields(
                suspect,
                PUBLIC_SUSPECT_FIELDS
            )
            for suspect in suspects
            if isinstance(suspect, dict)
        ] if isinstance(suspects, list) else [],

        "clues": [
            filter_public_fields(
                clue,
                PUBLIC_CLUE_FIELDS
            )
            for clue in clues
            if isinstance(clue, dict)
        ] if isinstance(clues, list) else [],
    }

def serialize_public_case(case):
    """Return only information accessible to the player."""

    public_data = build_public_data(case.public_data)

    return {
        "id": str(case.id),
        "title": case.title,
        "introduction": case.introduction,
        "crime_scene_description": case.crime_scene_description,
        **public_data,
    }

def format_evidence_catalogue():
    return "\n".join(
        f"{image_id}: {data['description']} "
        f"Environment: {data['environment']}"
        for image_id, data in EVIDENCE_IMAGE_CATALOGUE.items()
    )
    
def format_suspect_catalogue():
    return "\n".join(
        f"{image_id}: Age group: {data['age_group']}. "
        f"{data['description']}"
        for image_id, data in SUSPECT_IMAGE_CATALOGUE.items()
    )

@csrf_exempt
@require_POST
def generate_case(request):
    """Generate a detective case, save it, and return public information."""

    try:
      provider = get_provider_name()
      llm = create_llm(provider)
      
      logger.info("Active AI provider: %s", provider)

    except ProviderConfigurationError:
      logger.error("AI provider configuration is invalid.")

      return JsonResponse(
        {"error": "AI provider is not configured correctly."},
        status=500,
      )

    except Exception as error:
      logger.error(
        "AI client initialization failed: %s",
        type(error).__name__
      )

      return JsonResponse(
        {"error": "AI provider initialization failed."},
        status=500,
     )

    prompt = f"""
You are a mystery writer designing an interactive detective
investigation game called Echoes of Deception.

Create one original, fictional murder investigation set
between 1940 and 1949.

The investigation must be logically consistent, engaging,
historically plausible and fairly solvable through reasoning.

Return ONLY valid JSON.
Do not include Markdown, code fences or commentary.

MYSTERY CONSTRUCTION PROCESS:

Construct the mystery backwards from the actual crime.
Complete these planning stages internally:

1. Establish the crime:
   Determine the culprit, motive, method, location, time,
   access to the victim, opportunity, concealment and mistakes.

2. Establish the true timeline:
   Determine the chronological sequence of events, actual
   whereabouts of every suspect and relevant witnessed events.
   Ensure travel times and actions are physically plausible.

3. Construct the suspects:
   Establish relationships, motivations, knowledge, claimed
   alibis, concealed information and innocent explanations.

4. Derive the evidence:
   Create evidence from established events. Each item must
   contribute meaningfully to the investigation.
   
   Select illustrations whose physical characteristics
   and environments are compatible with the established
   events, evidence locations and crime timeline.

   Every evidence item must contribute meaningfully
   to the investigation.

   If suitable artwork is unavailable, revise the
   planned evidence or underlying events while
   preserving logical consistency.

5. Construct the public narrative:
   Present the established facts and claimed alibis without
   directly revealing the culprit.

6. Verify the solution:
   Reason using only the public information. Confirm that
   exactly one suspect fits the complete evidence and that
   competing explanations can be reasonably excluded.

Do not output these planning stages or internal reasoning.

Use exactly the following JSON structure:

{{
    "title": "Case title",
    "introduction": "Brief introduction to the investigation",
    "crime_scene_description": "Description of the crime scene",

    "victim": {{
        "name": "Victim name",
        "profile": "Victim background and relevant relationships",
        "image_id": "{VICTIM_IMAGE_ID}"
    }},

    "suspects": [
        {{
            "id": "suspect_1",
            "name": "Suspect name",
            "profile": "Background and relationship to the victim",
            "alibi": "Claimed whereabouts during the crime",
            "image_id": "Approved suspect image identifier"
        }}
    ],

    "clues": [
        {{
            "id": "clue_1",
            "name": "Evidence name",
            "location": "Where the evidence was discovered",
            "description": "Physical description of the evidence",
            "observation": "An important observable detail",
            "relevance": "Possible investigative significance",
            "image_id": "Approved evidence image identifier"
        }}
    ],

    "solution": {{
        "culprit_id": "suspect_1",
        "explanation": "Complete explanation of the crime",
        "evidence_ids": ["clue_1"]
    }}
}}

CASE REQUIREMENTS:

- Generate exactly one victim.
- Generate between {MIN_SUSPECTS} and {MAX_SUSPECTS} suspects.
- Generate exactly {EVIDENCE_COUNT} evidence items.
- Exactly one suspect must be the culprit.
- Suspect IDs and clue IDs must be unique within their
  respective collections.
- Every suspect must have a unique portrait identifier.
- Every required field must be present and non-empty.
- The culprit ID must reference an existing suspect.
- Supporting evidence IDs must be unique and reference
  existing clues.
- Do not introduce additional JSON fields.

APPROVED EVIDENCE ARTWORK CATALOGUE:

{format_evidence_catalogue()}

APPROVED SUSPECT PORTRAIT CATALOGUE:

{format_suspect_catalogue()}

APPROVED VICTIM IMAGE IDENTIFIER:

{VICTIM_IMAGE_ID}

IMAGE REQUIREMENTS:

- Use only identifiers listed in the approved artwork
  catalogues.

- Treat the artwork descriptions as fixed visual
  constraints when constructing the investigation.

- Select evidence illustrations based on their actual
  depicted objects, not merely their identifier categories.

- Evidence descriptions must match the selected artwork's
  visible physical characteristics, condition, colours
  and distinctive markings.

- Evidence locations must be compatible with the
  environments shown in the selected illustrations.

- Do not contradict visible damage, stains, engravings
  or other distinguishing characteristics.

- Do not infer unreadable text, exact watch times,
  chemical composition or ownership solely from
  an illustration.

- Not every visible detail needs to have investigative
  significance.

- Evidence names must be specific to the investigation
  rather than generic category labels.

- Select distinct evidence illustrations for different
  evidence items within the same case.

- Select suspect portraits compatible with the
  character's approximate age, gender and appearance.

- Treat portrait age groups as flexible visual guidance,
  not strict numerical age boundaries.

- Do not invent portrait identifiers for unavailable
  age or gender combinations.

- Do not assume a suspect's occupation, personality
  or criminal involvement from their appearance.

- Always use "{VICTIM_IMAGE_ID}" as the victim image_id.

- The victim illustration is a universal chalk outline
  independent of the victim's age, gender or identity.

- Treat the victim outline as a representative
  illustration, not as additional forensic evidence.

HISTORICAL AND NARRATIVE REQUIREMENTS:

- Establish the specific year and geographical setting
  within the introduction.
- Use historically appropriate technology, occupations,
  transportation, communication, language and institutions.
- Ensure forensic methods are plausible for the chosen
  period and location.
- Do not include mobile phones, modern computers, digital
  records, DNA profiling, GPS, modern surveillance or internet.
- All characters and criminal events must be fictional.
- Maintain a grounded, atmospheric detective-noir tone.
- Avoid unsupported historical claims.
- Consider diverse settings, occupations, relationships,
  motives, murder methods and investigative structures.
- Avoid defaulting to wealthy industrialists, inheritance
  disputes and isolated mansions.
- Do not default to a particular culprit demographic
  or position in the suspect list.
- Prioritize logical consistency over novelty.
- Keep the narrative manageable within the available
  evidence and text limits.

TIMELINE AND SUSPECT REQUIREMENTS:

- Establish a plausible time of death or estimated
  time-of-death window.
- Distinguish confirmed times, estimated times and
  times claimed by suspects.
- Precise timestamps require a credible source.
- Ensure events, travel times, physical evidence and
  opportunities remain chronologically consistent.
- Establish the culprit's motive, means and opportunity.
- Give every suspect a distinct relationship to the victim
  and a meaningful reason to be investigated.
- Construct specific, believable alibis covering the
  relevant crime window.
- Distinguish claimed whereabouts from verified facts.
- Do not make every suspect deliberately dishonest.
- Innocent suspects may conceal unrelated information
  for believable personal reasons.
- Every significant contradiction or suspicious action
  must have a logical explanation.
- Avoid stereotypes, coincidences and arbitrary behaviour
  as substitutes for investigative reasoning.

EVIDENCE REASONING REQUIREMENTS:

Each evidence item must distinguish physical description,
factual observation and investigative relevance.

DESCRIPTION:

- Describe the physical appearance and condition.
- Do not include deductions, accusations or speculation.

OBSERVATION:

- State a meaningful observable detail or established fact.
- Distinguish facts from assumptions.
- For forensic results, witness accounts or comparisons,
  establish the result and its credible source in the
  public information.
- Do not treat a possible future investigation as a
  completed investigation.
- Do not infer exact events or times from physical
  objects without sufficient supporting information.

RELEVANCE:

- Explain why the observation matters.
- Suggest specific investigative implications without
  presenting suspicion as proof.
- Distinguish possible interpretations from established facts.
- Do not directly identify the culprit.

EVIDENCE CONNECTIONS:

- Every evidence item must serve an investigative purpose.
- Derive evidence from the established crime and timeline.
- Decisive deductions must combine independent pieces
  of corroborating information.
- Motive, physical contact or a false alibi alone must
  not establish guilt.
- Consider reasonable alternative explanations for
  incriminating evidence.
- Evidence may serve overlapping functions, including
  timeline reconstruction, motive, physical connections,
  alibi contradictions and misleading leads.
- Do not force a fixed evidence order or formula.

RED HERRINGS AND FAIR SOLVABILITY:

- Include at least one meaningful misleading lead
  involving an innocent suspect.
- Derive misleading leads from established events,
  relationships or suspicious circumstances.
- Every significant red herring must have a believable
  innocent explanation supported by public information.
- Initially present multiple plausible suspects.
- Do not directly reveal the culprit through a public
  accusation or a single obvious clue.
- The complete public case must support exactly one
  defensible solution through combined reasoning.
- All decisive facts, forensic results, comparisons and
  facts required to exclude alternative culprits must
  appear explicitly within the public fields.
- A fact established internally during planning is not
  discoverable unless included in the public information.
- Do not require hypothetical future interrogation,
  unavailable records or unperformed forensic tests
  to establish guilt.
- Never require the investigator to guess.

PRIVATE SOLUTION REQUIREMENTS:

- Identify the actual culprit using culprit_id.
- Explain the motive, means, opportunity and relevant
  sequence of events.
- Explain how the supporting public evidence establishes
  guilt through corroborating deductions.
- Explain why reasonable competing suspects or
  interpretations do not fit the complete evidence.
- Resolve significant red herrings and contradictions.
- Reference relevant supporting clue IDs.
- Do not introduce new decisive facts or unsupported
  conclusions in the private solution.
- Prioritize the proof of guilt and resolution of
  competing explanations within the word limit.

TEXT LENGTH REQUIREMENTS:

- Title: maximum 8 words.
- Introduction: maximum 70 words.
- Crime scene description: maximum 70 words.
- Victim profile: maximum 45 words.
- Suspect profile: maximum 45 words.
- Suspect alibi: maximum 35 words.
- Evidence name: maximum 6 words.
- Evidence location: maximum 10 words.
- Evidence description: maximum 25 words.
- Evidence observation: maximum 25 words.
- Evidence relevance: maximum 25 words.
- Solution explanation: maximum 250 words.

FINAL INTERNAL VERIFICATION:

Before returning the JSON, verify that:

1. All required fields, counts and data types are correct.
2. All IDs, references and image identifiers are valid.
3. All text length requirements are satisfied.
4. The crime and suspect timelines are logically consistent.
5. Observations distinguish established facts from assumptions.
6. Every decisive deduction is supported by public information.
7. Reasonable alternative culprits can be excluded.
8. Significant red herrings have supported explanations.
9. Exactly one culprit fits the complete public evidence.
10. No public field directly reveals the final solution.
11. The investigation is historically plausible.
12. Every evidence description matches the selected artwork.
13. Evidence locations match the illustrated environments.
14. Every evidence item uses a distinct image identifier.
15. Suspect appearances are compatible with their portraits.
16. The victim uses the universal victim image identifier.
17. No deduction relies solely on ambiguous or decorative
    artwork details.
18. Evidence names are specific to the investigation.

If any requirement fails, revise the case internally
before returning it.

Return the complete JSON object.
Do not include internal reasoning or additional fields.
Do not truncate the response.
"""

    try:
        response = llm.invoke(prompt)
        content = extract_response_text(response)
        
        logger.info(
            "%s finish reason: %s",
            provider,response.response_metadata.get("finish_reason")
        )

        logger.info(
          "%s usage metadata: %s",
          provider,
          response.usage_metadata
        )

        logger.info(
         "%s response length: %s",
         provider,
         len(content)
      )
        
    except Exception as error:
        logger.error(
            "AI invocation failed: %s",
            type(error).__name__
        )
        
        return JsonResponse(
            {"error": "AI invocation failed. Check the Django terminal."},
            status=502,
        )
        
    if not content:
        logger.error("AI returned no usable text.")
        return JsonResponse(
            {"error": "AI returned no usable text."},
            status=502,
        )

    # Handle JSON wrapped in Markdown fences, if returned.
    if content.startswith("```"):
      lines = content.splitlines()

      if lines and lines[0].startswith("```"):
        lines = lines[1:]

      if lines and lines[-1].strip() == "```":
        lines = lines[:-1]

      content = "\n".join(lines).strip()

    # Stage 2: Parse generated JSON

    try:
        case_data = json.loads(content)

    except json.JSONDecodeError as error:
        logger.error(
            "AI returned invalid JSON. "
            "Line: %s, Column: %s, Position: %s",
            error.lineno,
            error.colno,
            error.pos
        )

        logger.error(
            "Total response length: %s",
            len(content)
        )

        return JsonResponse(
            {"error": "AI returned invalid JSON. Try again."},
            status=502,
        )

    # Stage 3: Validate generated case

    try:
        validate_case(case_data)

    except ValueError as error:
        logger.warning(
            "Generated case failed validation: %s",
            error
        )

        return JsonResponse(
            {"error": "Generated case failed validation. Try again."},
            status=502,
        )

    # Stage 4: Save validated case

    try:
        saved_case = Case.objects.create(
            title=case_data["title"],
            introduction=case_data["introduction"],
            crime_scene_description=case_data[
                "crime_scene_description"
            ],
            public_data=build_public_data(case_data),
            solution=case_data["solution"],
        )

    except Exception as error:
        logger.error(
            "Case persistence failed. Error type: %s",
            type(error).__name__
        )

        return JsonResponse(
            {"error": "Unable to save the generated case."},
            status=500,
        )

    return JsonResponse(
        serialize_public_case(saved_case),
        status=201,
    )
@require_GET
def get_case(request, case_id):
    """Return public information for a saved detective case."""

    try:
        parsed_id = UUID(str(case_id))

    except (TypeError, ValueError, AttributeError):
        return JsonResponse(
            {"error": "Invalid case id"},
            status=400,
        )

    try:
        case = Case.objects.get(id=parsed_id)

    except Case.DoesNotExist:
        return JsonResponse(
            {"error": "Case not found"},
            status=404,
        )

    return JsonResponse(
        serialize_public_case(case),
        status=200,
    )