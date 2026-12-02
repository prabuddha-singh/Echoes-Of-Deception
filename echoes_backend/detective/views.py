
import json
import logging
import os

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.views.decorators.http import require_GET
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from uuid import UUID

from .models import Case
from .caseConstraints import(
    MIN_SUSPECTS,
    MAX_SUSPECTS,
    EVIDENCE_COUNT,
    EVIDENCE_IMAGE_IDS,
    SUSPECT_IMAGE_IDS,
    VICTIM_IMAGE_IDS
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

        return "\n".join(text_parts).strip()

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

    if not required_fields.issubset(data):
        raise ValueError(
            "The generated case is missing required fields."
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

        if clue["image_id"] not in EVIDENCE_IMAGE_IDS:
            raise ValueError("Invalid evidence image ID.")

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

@csrf_exempt
@require_POST
def generate_case(request):
    """Generate a detective case, save it, and return public information."""

    api_key = os.getenv("GOOGLE_API_KEY")

    if not api_key:
        return JsonResponse(
            {"error": "Gemini API key is not configured."},
            status=500,
        )

    prompt = prompt = f"""
You are a mystery writer designing an interactive detective
investigation game called Echoes of Deception.

Create one original, fictional murder investigation set
during the 1940s.

Return ONLY valid JSON.
Do not include Markdown, code fences or commentary.

Use exactly the following JSON structure:

{{
    "title": "Case title",
    "introduction": "Brief introduction to the investigation",
    "crime_scene_description": "Description of the crime scene",

    "victim": {{
        "name": "Victim name",
        "profile": "Victim background and relevant relationships",
        "image_id": "Approved victim image identifier"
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
- Every suspect must have a unique ID.
- Every clue must have a unique ID.
- Every suspect must have a unique portrait identifier.
- Every required field must be present and non-empty.
- The culprit ID must reference an existing suspect.
- Supporting evidence IDs must reference existing clues.

APPROVED EVIDENCE IMAGE IDENTIFIERS:

{", ".join(EVIDENCE_IMAGE_IDS)}

APPROVED SUSPECT IMAGE IDENTIFIERS:

{", ".join(SUSPECT_IMAGE_IDS)}

APPROVED VICTIM IMAGE IDENTIFIERS:

{", ".join(VICTIM_IMAGE_IDS)}

IMAGE REQUIREMENTS:

- Use only the approved image identifiers.
- Evidence descriptions must match their selected illustrations.
- Suspect portraits must match their approximate age and gender.
- Victim illustrations must match the victim.
- Never invent additional image identifiers.

HISTORICAL REQUIREMENTS:

- All events must take place between 1940 and 1949.
- Use historically appropriate technology, occupations,
  transportation, communication and forensic methods.
- Do not include mobile phones, computers, digital records,
  DNA profiling, GPS, modern surveillance systems or internet.
- Maintain a grounded, atmospheric detective-noir tone.
- All characters and events must be fictional.

MYSTERY DESIGN REQUIREMENTS:

- Establish a clear motive, opportunity and means for the culprit.
- Construct a consistent timeline of events.
- Give innocent suspects plausible motives or suspicious
  circumstances without making them equally guilty.
- Include meaningful connections between evidence items.
- Include contradictions that reward careful investigation.
- Red herrings must have reasonable innocent explanations.
- The culprit must be uniquely identifiable through reasoning.
- The solution must explain how the supporting evidence
  establishes the culprit's guilt.
- Do not introduce decisive evidence exclusively inside
  the private solution.
- Do not rely on coincidence or unsupported assumptions.
- Do not directly reveal the culprit in any public field.
- Suspect alibis represent claims, not verified facts.
- Evidence relevance must suggest investigative possibilities
  without explicitly revealing the final solution.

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

Before returning the JSON, internally verify that:

1. All required fields are present.
2. All object counts are correct.
3. All image identifiers are approved.
4. All references point to existing IDs.
5. The timeline is logically consistent.
6. Only one suspect fits the complete solution.
7. The public information does not reveal the solution directly.

Return the complete JSON object.
Do not include your internal reasoning.
Do not truncate the response.
"""

    try:
        llm = ChatGoogleGenerativeAI(
            model="gemini-3.6-flash",
            google_api_key=api_key,
            temperature=0.2,
            timeout=60,
            max_retries=2,
            max_output_tokens=4096,
            response_mime_type = "application/json",
        )

        response = llm.invoke(prompt)
        content = extract_response_text(response)
        
        logger.info(
            "Gemini finish reason: %s",
            response.response_metadata.get("finish_reason")
        )
        
        logger.info(
            "Gemini usage metadata: %s",
            response.usage_metadata
        )
        
        logger.info(
            "Gemini response length: %s",
            len(content)
        )
        
        logger.info(
            "Gemini response ending: %r",
            content[-600:]
        )

        if not content:
            logger.error("Gemini returned no usable text.")
            return JsonResponse(
                {"error": "Gemini returned no usable text."},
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

        case_data = json.loads(content)
        validate_case(case_data)

        saved_case = Case.objects.create(
            title=case_data["title"],
            introduction=case_data["introduction"],
            crime_scene_description=case_data["crime_scene_description"],
            public_data={
                "suspects": case_data["suspects"],
                "clues": case_data["clues"],
            },
            solution=case_data["solution"],
        )

        # Deliberately exclude the solution from the public response.
        return JsonResponse(
            {
                "id": str(saved_case.id),
                "title": saved_case.title,
                "introduction": saved_case.introduction,
                "crime_scene_description": saved_case.crime_scene_description,
                "suspects": saved_case.public_data["suspects"],
                "clues": saved_case.public_data["clues"],
            },
            status=201,
        )

    except json.JSONDecodeError as error:
        logger.error(
            "Gemini returned invalid JSON."
            "Line: %s, Column: %s, Position: %s",
            error.lineno,
            error.colno,
            error.pos
        )
        logger.error(
           "Malformed response near error: %r",
           content[max(0, error.pos - 200):error.pos + 200] 
        )
        
        logger.error("Total response length: %s", len(content))
        
        return JsonResponse(
            {"error": "Gemini returned invalid JSON. Try again."},
            status=502,
        )

    except ValueError as error:
        logger.warning("Generated case failed validation: %s", error)
        return JsonResponse(
            {"error": str(error)},
            status=502,
        )

    except Exception:
        logger.exception("Case generation failed.")
        return JsonResponse(
            {"error": "Case generation failed. Check the Django terminal."},
            status=502,
        )
@require_GET
def get_case(request,case_id):
    """Return public information for a saved detective case"""

    try:
        parsed_id = UUID(str(case_id))
    except (TypeError, ValueError, AttributeError):
        return JsonResponse(
            {"error" : "Invalid case id"},
            status = 400,
        )

    try:
        case = Case.objects.get(id=parsed_id)
    except Case.DoesNotExist:
        return JsonResponse(
            {"error" : "Case not found"},
            status = 404,
        )

    return JsonResponse(
        {
        "id": str(case.id),
        "title": case.title,
        "introduction": case.introduction,
        "crime_scene_description": case.crime_scene_description,
        "suspects": case.public_data.get("suspects", []),
        "clues": case.public_data.get("clues", []),
        }
    )
