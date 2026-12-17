"""A single bounded generation request. No direct DB writes or private logging."""
from copy import deepcopy
import json
import re
from time import perf_counter, sleep

from ..ai_provider import (DEFAULT_TEMPERATURE, extract_response_text, groq_stage_temperature,
                           stage_output_options)
from ..caseConstraints import GEMINI_MODEL, GROQ_MODEL
from ..imageCatalogue import EVIDENCE_IMAGE_CATALOGUE
from .canonical_generator import GenerationMetrics, extract_response_metrics
from .canonical_validator import parse_timestamp
from .case_validation import (SOLUTION_KEYS, CaseError, check, exact, kind, refs, safe_segment, strict_json, text,
                              validate_complete, validate_text_fields)
from .mystery_prompt import configure, generation_prompt, review_prompt, correction_prompt
from .rate_limit import permanent_limit, provider_error, retry_delay, seconds, token_limit_details


class GenerationFailure(Exception):
    def __init__(self, public_message, diagnostic):
        super().__init__(public_message)
        self.diagnostic = diagnostic


def safe_finish(reason):
    # Never copy arbitrary metadata to the terminal, even on a failed request.
    if not reason:
        return None
    known = {"stop", "end_turn", "length", "max_tokens", "safety", "content_filter",
             "recitation", "other", "error", "blocklist", "prohibited_content",
             "malformed_function_call", "tool_calls", "function_call", "language",
             "finish_reason_unspecified", "spii", "image_safety", "unexpected_tool_call"}
    return reason if reason.lower().removeprefix("finishreason.") in known else "unrecognized"


def retry_decision(error, status, attempt, waited, remaining):
    if status != 429:
        return None, "provider invocation failed"
    if attempt:
        return None, "rate-limit retry exhausted"
    if permanent_limit(error):
        return None, "non-retryable quota or request size"
    delay = retry_delay(error)
    if (delay > seconds("AI_MAX_RETRY_WAIT_SECONDS", 65, 300)
            or waited + delay > seconds("AI_MAX_TOTAL_WAIT_SECONDS", 120, 600)
            or delay + 0.001 >= remaining):
        return None, "rate-limit delay exceeds request budget"
    return delay, None


def request_provider(client, prompt, metrics, stage, deadline):
    stats = metrics[stage]
    provider = metrics.get("provider")
    budget, overrides = stage_output_options(provider, stage)
    if provider == "groq":
        overrides["temperature"] = groq_stage_temperature(stage)
    stats.update(prompt_characters=len(prompt), output_token_budget=budget,
                 temperature=overrides.get("temperature", DEFAULT_TEMPERATURE))
    for attempt in range(2):
        remaining = deadline - perf_counter()
        if remaining < 0.001:
            break
        options = {"timeout": min(180, remaining), **overrides}
        if provider == "gemini":
            # The installed Gemini adapter maps max_retries to total SDK attempts.
            options["max_retries"] = 1
        stats["attempts"] += 1
        metrics["provider_attempts"] += 1
        metrics["rate_limit_retries"] += attempt
        start = perf_counter()
        try:
            response = client.invoke(prompt, **options)
        except Exception as exc:
            error, status = provider_error(exc)
            if status == 413:
                stats.update(token_limit_details(error))
                stats["model"] = {"groq": GROQ_MODEL, "gemini": GEMINI_MODEL}.get(provider)
                stats["attempt_number"] = attempt + 1
                if attempt:
                    stats["previous_status_code"] = stats["status_code"]
                    stats["previous_error_type"] = stats["error_type"]
            stats["error_type"] = type(error).__name__
            stats["status_code"] = status
            if status == 429:
                stats["rate_limited"] = True
            delay, reason = retry_decision(error, status, attempt, metrics["wait_seconds"],
                                           deadline - perf_counter())
            if delay is None:
                metrics["provider_error"] = stage
                metrics["provider_error_type"] = stats["error_type"]
                if status is not None:
                    metrics["provider_status_code"] = status
                raise GenerationFailure("AI invocation failed. Check the Django terminal.",
                                        reason) from exc
        else:
            if perf_counter() < deadline:
                return response
            break
        finally:
            elapsed = perf_counter() - start
            stats["seconds"] = round(stats["seconds"] + elapsed, 4)
            metrics["provider_seconds"] = round(metrics["provider_seconds"] + elapsed, 4)
        stats["wait_seconds"] = delay
        metrics["wait_seconds"] += delay
        if delay:
            sleep(delay)
    raise GenerationFailure("AI invocation failed. Check the Django terminal.",
                            "generation request deadline exceeded")


def invoke(client, stage, prompt, metrics, deadline=None):
    if deadline is None:
        deadline = perf_counter() + seconds("AI_REQUEST_TIMEOUT_SECONDS", 420, 900)
    for counter in ("provider_attempts", "rate_limit_retries", "wait_seconds", "provider_seconds"):
        metrics.setdefault(counter, 0)
    metrics["stage"] = stage
    item = GenerationMetrics()
    metrics["calls"] += 1
    metrics[stage] = dict(seconds=0, attempts=0, wait_seconds=0, finish_reason=None)
    response = request_provider(client, prompt, metrics, stage, deadline)
    extract_response_metrics(response, item)
    metrics[stage].update(input_tokens=item.input_tokens, output_tokens=item.output_tokens,
                          reasoning_tokens=item.reasoning_tokens, total_tokens=item.total_tokens,
                          finish_reason=safe_finish(item.finish_reason))
    raw = extract_response_text(response)
    if not raw or not raw.strip():
        raise GenerationFailure("AI returned no usable text.", "response.content: empty or unusable text")
    if (item.finish_reason or "").lower().split(".")[-1] not in ("", "stop", "end_turn"):
        raise GenerationFailure("AI returned invalid JSON. Try again.", "response.finish_reason: provider did not finish normally")
    raw = raw.strip()
    if stage == "generation" and raw.startswith("\x60\x60\x60"):
        lines = raw.splitlines()[1:]
        if lines and lines[-1].strip() == "\x60\x60\x60":
            lines.pop()
        raw = "\n".join(lines)
    try:
        return strict_json(raw)
    except (ValueError, RecursionError) as exc:
        if isinstance(exc, CaseError):
            reason = exc.diagnostic
        elif isinstance(exc, json.JSONDecodeError):
            reason = f"malformed JSON at line {exc.lineno}, column {exc.colno}"
        elif isinstance(exc, RecursionError):
            reason = "JSON nesting exceeds parser limit"
        elif isinstance(exc, UnicodeError):
            reason = "JSON contains invalid Unicode"
        else:
            reason = "JSON number exceeds parser limits"
        raise GenerationFailure("AI returned invalid JSON. Try again.", reason) from exc


def locate(case, path, context="correction.path"):
    check(text(path), f"{context}: expected nonempty field path")
    check(len(path) < 200, f"{context}: field path exceeds 199 characters")
    current = case
    for index, part in enumerate(path.split(".")):
        # Segment text may be untrusted. Report its position, never its contents.
        label = f"{context} segment {index}"
        if isinstance(current, list):
            check(re.fullmatch(r"0|[1-9][0-9]?", part), f"{label}: invalid array index")
            check(int(part) < len(current), f"{label}: array index out of bounds")
            current = current[int(part)]
        else:
            check(isinstance(current, dict), f"{label}: cannot traverse a scalar")
            check(part in current, f"{label}: field does not exist")
            current = current[part]
    return current


# Only listed leaves may change. Evidence artwork is the only editable identifier.
EDITABLE = re.compile(
    r"title|introduction|crime_scene_description|victim\.profile|suspects\.\d\.(?:profile|alibi)|"
    r"clues\.\d\.(?:name|description|observation|relevance|location|image_id)|solution\.explanation|"
    r"solution\.people\.suspect_\d\.(?:additional_details|knowledge|lies|concealed_information|"
    r"explanation|rounds\.\d\.\d\.(?:question|answer|emotion))"
)


def normalize_review_path(case, path, context="review.path"):
    """Resolve only literal indices and unique record IDs, then validate the path."""
    check(text(path), f"{context}: expected nonempty field path")
    check(len(path) < 200, f"{context}: field path exceeds 199 characters")
    for index, segment in enumerate(path.split(".")):
        check(re.fullmatch(r"[^.\[\]\s]+(?:\[[0-9]+\])*", segment),
              f"{context} segment {index}: malformed path or bracket index")
    parts = re.sub(r"\[([0-9]+)\]", r".\1", path).split(".")
    if len(parts) > 1 and parts[0] in ("suspects", "clues") and not parts[1].isdigit():
        matches = [i for i, record in enumerate(case[parts[0]]) if record["id"] == parts[1]]
        check(matches, f"{context} segment 1: unknown entity identifier")
        check(len(matches) == 1, f"{context} segment 1: ambiguous entity identifier")
        parts[1] = str(matches[0])
    canonical = ".".join(parts)
    locate(case, canonical, context)
    check(all(map(safe_segment, parts)), f"{context}: field outside review schema")
    return canonical


def review_question_ids(people, selections, passed):
    """Expand one-based option choices using only the validated interview bank."""
    if not isinstance(selections, dict):
        return selections  # Existing flat ID validation runs in review().
    if not passed and not selections:
        return []
    exact(selections, people, "review.question_ids")
    ids = []
    for sid, person in people.items():
        path = f"review.question_ids.{sid}"
        choices = selections[sid]
        check(isinstance(choices, list) and len(choices) == 3, f"{path}: expected three choices")
        for turn, choice in enumerate(choices):
            check(type(choice) is int and 1 <= choice <= 3,
                  f"{path}.{turn}: expected integer option 1-3")
            ids.append(person["rounds"][turn][choice - 1]["id"])
    return ids


def review(case, result):
    exact(result, ("verdict", "issues", "evidence_ids", "question_ids", "support"), "review")
    validate_text_fields(result, ("verdict", "support"), "review")
    check(result["verdict"] in ("PASS", "FAIL"), "review.verdict: expected PASS or FAIL")
    check(isinstance(result["issues"], list), f"review.issues: expected array, got {kind(result['issues'])}")
    blockers = {}
    for i, issue in enumerate(result["issues"]):
        context = f"review.issues.{i}"
        fields = ("severity", "path", "reason", "fix")
        exact(issue, fields, context)
        validate_text_fields(issue, fields, context)
        check(issue["severity"] in ("minor", "blocking"), f"{context}.severity: expected minor or blocking")
        path = normalize_review_path(case, issue["path"], context+".path")
        if issue["severity"] == "blocking":
            blockers.setdefault(path, []).append([issue["reason"], issue["fix"]])
    passed = result["verdict"] == "PASS"
    if passed:
        check(not blockers, "review.verdict: PASS conflicts with blocking issues")
    else:
        check(blockers, "review.verdict: FAIL requires at least one blocking issue")
    slots = {}
    for person, detail in case["solution"]["people"].items():
        for turn, options in enumerate(detail["rounds"]):
            for option in options:
                slots[option["id"]] = (person, turn)
    ids = review_question_ids(case["solution"]["people"], result["question_ids"], passed)
    evidence = result["evidence_ids"]
    refs(ids, slots, passed, path="review.question_ids", target="question")
    refs(evidence, {c["id"] for c in case["clues"]}, passed, path="review.evidence_ids", target="clue")
    turns = dict.fromkeys(case["solution"]["people"], 0)
    for i, key in enumerate(ids):
        person, turn = slots[key]
        check(turns[person] == turn, f"review.question_ids.{i}: {person} expected round index "
              f"{turns[person]}, got {turn} (skipped or repeated round)")
        turns[person] += 1
    if passed:
        for sid, count in turns.items():
            check(count == 3, f"review.question_ids: {sid} expected 3 rounds, got {count}")
        support = result["support"]
        cited = set(re.findall(r"\bclue_\d+\b", support))
        selected = set(re.findall(r"\bs\d+r\d+q\d+\b", support))
        check(cited, "review.support: missing clue citation")
        check(cited <= set(evidence), "review.support: clue citation absent from review.evidence_ids")
        check(selected, "review.support: missing question citation")
        check(selected <= set(ids), "review.support: question citation absent from selected path")
        check(set(case["solution"]["evidence_ids"]) <= set(evidence),
              "review.evidence_ids: missing required supporting evidence")
    return blockers


def repair(case, issues, patch):
    exact(patch, issues, "correction")
    updated = deepcopy(case)
    changed = False
    for path, value in patch.items():
        check(EDITABLE.fullmatch(path), "correction: protected field cannot be edited")
        validate_text_fields(patch, (path,), "correction")
        original = locate(case, path)
        if value != original:
            changed = True
        parent, field = path.rsplit(".", 1) if "." in path else (None, path)
        target = locate(updated, parent) if parent else updated
        target[field] = value
    check(changed, "Correction did not change any fields.")
    return updated

def normalize_case_structure(case):
    if not isinstance(case, dict):
        return case

    solution = case.get("solution")

    if not isinstance(solution, dict):
        return case

    # Leave duplicates at the root so strict validation rejects even identical copies.
    for key in SOLUTION_KEYS:
        if key in case and key not in solution:
            solution[key] = case.pop(key)

    return case

def normalize_timeline(case):
    """Stable sort only when every original event and reference can be mapped safely."""
    solution = case.get("solution") if isinstance(case, dict) else None
    if not isinstance(solution, dict):
        return case
    events = solution.get("timeline")
    links = solution.get("links")
    if not isinstance(events, list) or not isinstance(links, dict):
        return case

    # Leave malformed input untouched for the normal validator and its diagnostics.
    instants = {}
    for event in events:
        if not isinstance(event, dict) or not isinstance(event.get("time"), str):
            return case
        key = event.get("id")
        if not isinstance(key, str) or key in instants:
            return case
        instant = parse_timestamp(event["time"], "time", [])
        if instant is None:
            return case
        instants[key] = instant

    sequential = [f"event_{i+1:03d}" for i in range(len(events))]
    if instants.keys() != set(sequential):
        return case
    ordered = sorted(events, key=lambda event: instants[event["id"]])
    if ordered == events and list(instants) == sequential:
        return case

    mapping = {event["id"]: new_id for event, new_id in zip(ordered, sequential)}
    death = solution.get("death_event_id")
    if not isinstance(death, str) or death not in mapping:
        return case
    updated_links = {}
    for clue_id, link in links.items():
        ids = link.get("event_ids") if isinstance(link, dict) else None
        if not isinstance(ids, list) or not ids:
            return case
        if any(not isinstance(key, str) or key not in mapping for key in ids) or len(set(ids)) != len(ids):
            return case
        updated_links[clue_id] = dict(link, event_ids=[mapping[key] for key in ids])

    timeline = [dict(event, id=mapping[event["id"]]) for event in ordered]
    return dict(case, solution=dict(solution, timeline=timeline, links=updated_links,
                                    death_event_id=mapping[death]))


def normalize_artwork_descriptions(case, config):
    if not isinstance(case, dict):
        return case
    clues = case.get("clues")
    if not isinstance(clues, list):
        return case
    for clue in clues:
        if not isinstance(clue, dict):
            continue
        image_id = clue.get("image_id")
        if not isinstance(image_id, str):
            continue
        if (
            image_id in config.art.evidence_image_ids
            and image_id in EVIDENCE_IMAGE_CATALOGUE
        ):
            clue["description"] = EVIDENCE_IMAGE_CATALOGUE[image_id]["description"]
    return case


def generate(client, metrics, *, started_at=None):
    deadline = (perf_counter() if started_at is None else started_at) + seconds(
        "AI_REQUEST_TIMEOUT_SECONDS", 420, 900)
    metrics["sdk_retry_limit"] = 0
    metrics["stage"] = "configuration"
    config = configure()
    case = invoke(client, "generation", generation_prompt(config), metrics, deadline)
    case = normalize_case_structure(case)
    case = normalize_artwork_descriptions(case, config)
    for attempt in range(2):
        stage = "revalidation" if attempt else "validation"
        metrics["stage"] = stage
        diagnostics = {}
        start = perf_counter()
        try:
            case = normalize_timeline(case)
            issues = validate_complete(case, config, diagnostics=diagnostics,
                                       allow_alibi_correction=not attempt)
        finally:
            metrics[stage] = round(perf_counter()-start, 5)
            if diagnostics:
                metrics[stage+"_issues"] = diagnostics
        if not issues:
            stage = "reverification" if attempt else "verification"
            result = invoke(client, stage, review_prompt(case, config), metrics, deadline)
            issues = review(case, result)
            metrics[stage]["verdict"] = result["verdict"]
            if issues:
                metrics[stage]["blockers"] = list(issues)
        if not issues:
            if perf_counter() >= deadline:
                raise GenerationFailure("AI invocation failed. Check the Django terminal.",
                                        "generation request deadline exceeded")
            return case
        check(not attempt, "blocking issues remain after the single correction attempt")
        check(all(EDITABLE.fullmatch(path) for path in issues),
              "blocking issue targets a protected field outside the correction allowlist")
        changes = invoke(client, "correction", correction_prompt(case, config, issues), metrics, deadline)
        metrics["stage"] = "correction_application"
        corrected = repair(case, issues, changes)
        corrected = normalize_artwork_descriptions(corrected, config)
        check(corrected != case, "Correction made no effective change after artwork normalization.")
        case = corrected
