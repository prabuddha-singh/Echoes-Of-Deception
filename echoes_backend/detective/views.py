
from time import perf_counter
import logging

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt, ensure_csrf_cookie
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST
from django.views.decorators.http import require_GET
from dotenv import load_dotenv
from uuid import UUID

from .models import Case
from .caseConstraints import(
    PUBLIC_VICTIM_FIELDS,
    PUBLIC_SUSPECT_FIELDS,
    PUBLIC_CLUE_FIELDS,
)

from .ai_provider import (
    get_provider_name,
    create_llm,
    ProviderConfigurationError,
)

from .generation.case_validation import CaseError, validate_case, strict_json
from .generation.pipeline import generate, GenerationFailure

load_dotenv()

logger = logging.getLogger(__name__)


def health_check(request):
    return JsonResponse({
        "status": "ok",
        "message": "Echoes of Deception backend is running",
    })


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

@csrf_exempt
@require_POST
def generate_case(request):
    """Generate a detective case, save it, and return public information."""

    start = perf_counter()
    try:
        provider = get_provider_name()
        llm = create_llm(provider)
    except ProviderConfigurationError:
        logger.error("AI provider configuration is invalid.")
        return JsonResponse({"error": "AI provider is not configured correctly."}, status=500)
    except Exception:
        logger.error("AI client initialization failed.")
        return JsonResponse({"error": "AI provider initialization failed."}, status=500)

    logger.info("Active AI provider: %s", provider)
    metrics = {"calls": 0, "provider": provider}
    try:
        try:
            case_data = generate(llm, metrics, started_at=start)
        except GenerationFailure as failure:
            logger.warning("Generation failed stage=%s: %s", metrics["stage"], failure.diagnostic)
            return JsonResponse({"error": str(failure)}, status=502)
        except Exception as error:
            # Never log model content, arbitrary validation messages or provider exceptions.
            reason = error.diagnostic if isinstance(error, CaseError) else "Internal processing exception"
            logger.warning("Generation failed stage=%s: %s", metrics.get("stage", "configuration"), reason)
            return JsonResponse({"error": "Generated case failed validation. Try again."}, status=502)

        metrics["stage"] = "persistence"
        before = perf_counter()
        try:
            saved = Case.objects.create(
                title=case_data["title"], introduction=case_data["introduction"],
                crime_scene_description=case_data["crime_scene_description"],
                public_data=build_public_data(case_data), solution=case_data["solution"],
            )
        except Exception:
            logger.error("Generation failed stage=persistence: database write failed.")
            return JsonResponse({"error": "Unable to save the generated case."}, status=500)
        finally:
            metrics["persistence"] = round(perf_counter()-before, 5)
        request.session[f"play:{saved.pk}"] = True
        metrics["accepted"] = True
        metrics["stage"] = "complete"
        return JsonResponse(serialize_public_case(saved), status=201)
    finally:
        metrics["total_seconds"] = round(perf_counter()-start, 4)
        logger.info("Generation metrics %s", metrics)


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

def playable(request, case_id):
    if not request.session.get(f"play:{case_id}"):
        return None
    case = Case.objects.filter(pk=case_id).first()
    if case and isinstance(case.solution, dict) and "people" in case.solution:
        return case
    return None


def options(solution):
    for sid, person in solution["people"].items():
        for turn, row in enumerate(person["rounds"], 1):
            yield sid, turn, row


def journal_entry(person, turn, item):
    return {"suspect_id": person, "round": turn,
            **filter_public_fields(item, ("id", "question", "answer", "emotion"))}


def reveal(solution):
    return {
        "accused_id": solution["accused_id"],
        "correct": solution["accused_id"] == solution["culprit_id"],
        "culprit_id": solution["culprit_id"], "explanation": solution["explanation"],
        "evidence_ids": solution["evidence_ids"], "actual_sequence": solution["actual_sequence"],
    }


@never_cache
@ensure_csrf_cookie
@require_GET
def investigation(request, case_id):
    case = playable(request, case_id)
    if not case:
        return JsonResponse({"error": "Investigation unavailable."}, status=404)
    solution = case.solution
    chosen = solution.get("selected", [])
    journal = {}
    available = {}
    for sid, turn, row in options(solution):
        item = next((q for q in row if q["id"] in chosen), None)
        if item:
            journal[item["id"]] = journal_entry(sid, turn, item)
        elif sid not in available and "accused_id" not in solution:
            available[sid] = {"round": turn, "questions": [
                filter_public_fields(q, ("id", "question")) for q in row]}
    details = {key: person["additional_details"] for key, person in solution["people"].items()
               if isinstance(person.get("additional_details"), str)}
    body = {"journal": [journal[q] for q in chosen], "available": available,
            "additional_details": details}
    if "accused_id" in solution:
        body["solution"] = reveal(solution)
    return JsonResponse(body)


@never_cache
@require_POST
def play(request, case_id, action):
    case = playable(request, case_id)
    if not case:
        return JsonResponse({"error": "Investigation unavailable."}, status=404)
    solution = case.solution
    if "accused_id" in solution:
        return JsonResponse({"error": "Investigation closed."}, status=409)
    key = "question_id" if action == "interrogate" else "suspect_id"
    try:
        data = strict_json(request.body.decode()) if request.content_type == "application/json" else None
        if not isinstance(data, dict) or set(data) != {key} or not isinstance(data[key], str):
            raise ValueError
    except (ValueError, RecursionError):
        return JsonResponse({"error": "Invalid selection."}, status=400)
    choice = data[key]
    if action == "interrogate":
        selected = solution.get("selected", [])
        pending = set()
        for sid, turn, row in options(solution):
            if sid in pending or any(q["id"] in selected for q in row):
                continue
            pending.add(sid)
            item = next((q for q in row if q["id"] == choice), None)
            if item:
                break
        else:
            return JsonResponse({"error": "Question unavailable."}, status=409)
        updated = dict(solution, selected=selected+[choice])
        body = journal_entry(sid, turn, item)
    else:
        if choice not in solution["people"]:
            return JsonResponse({"error": "Unknown suspect."}, status=400)
        updated = dict(solution, accused_id=choice)
        body = reveal(updated)
    # Compare-and-swap prevents concurrent requests revealing two answers for one round.
    if not Case.objects.filter(pk=case.pk, solution=solution).update(solution=updated):
        return JsonResponse({"error": "Investigation changed. Refresh."}, status=409)
    return JsonResponse(body)
