"""Validate the existing public case contract and the complete private case."""
import json
import re

from ..caseConstraints import (
    MIN_SUSPECTS, MAX_SUSPECTS, EVIDENCE_COUNT, EVIDENCE_IMAGE_IDS,
    SUSPECT_IMAGE_IDS, VICTIM_IMAGE_IDS,
    PUBLIC_VICTIM_FIELDS, PUBLIC_SUSPECT_FIELDS, PUBLIC_CLUE_FIELDS,
)
from ..imageCatalogue import EVIDENCE_IMAGE_CATALOGUE
from .canonical_constraints import MAX_TIMELINE_EVENTS
from .canonical_validator import parse_timestamp
from .text_constraints import SUSPECT_TEXT_CONSTRAINTS


class CaseError(ValueError):
    """Keep legacy exception strings where required. Log only controlled diagnostics."""

    def __init__(self, message, *, path=None, detail=None):
        super().__init__(message)
        self.diagnostic = f"{path}: {detail or message}" if path else message


def check(condition, message):
    if not condition:
        raise CaseError(message)


def kind(value):
    return {str: "string", list: "array", dict: "object", bool: "boolean",
            int: "integer", float: "number", type(None): "null"}.get(type(value), "other")


def text_problem(value):
    if not isinstance(value, str):
        return f"expected string, got {kind(value)}"
    if not value.strip():
        return "blank string"
    if "\x00" in value:
        return "string contains a null character"
    return None


def text(value):
    return text_problem(value) is None


def validate_text_fields(data, fields, context):
    for field in fields:
        path = f"{context}.{field}" if context else field
        check(field in data, f"{path}: missing required field")
        problem = text_problem(data[field])
        if problem:
            raise CaseError(f"{path}: {problem}")


def array(value, path, minimum, maximum):
    check(isinstance(value, list), f"{path}: expected array, got {kind(value)}")
    expected = str(minimum) if minimum == maximum else f"{minimum}-{maximum}"
    check(minimum <= len(value) <= maximum,
          f"{path}: expected {expected} entries, got {len(value)}")


def validate_case(data, *, defer_evidence_images=False):
    """Validate the public case contract and the original solution fields."""
    check(isinstance(data, dict), f"case: expected object, got {kind(data)}")
    missing = CASE_KEYS - data.keys()
    if missing:
        raise CaseError("case: missing required fields " + ", ".join(sorted(missing)))
    validate_text_fields(data, ("title", "introduction", "crime_scene_description"), "")
    check(len(data["title"]) <= 255, f"title: maximum 255 characters, got {len(data['title'])}")
    victim = data["victim"]
    check(isinstance(victim, dict), f"victim: expected object, got {kind(victim)}")
    validate_text_fields(victim, ("name", "profile", "image_id"), "victim")
    if victim["image_id"] not in VICTIM_IMAGE_IDS:
        raise CaseError("Invalid victim image ID.", path="victim.image_id")

    array(data["suspects"], "suspects", MIN_SUSPECTS, MAX_SUSPECTS)
    array(data["clues"], "clues", EVIDENCE_COUNT, EVIDENCE_COUNT)
    suspect_ids = set()
    portraits = set()
    for i, suspect in enumerate(data["suspects"]):
        path = f"suspects.{i}"
        check(isinstance(suspect, dict), f"{path}: expected object, got {kind(suspect)}")
        validate_text_fields(suspect, ("id", "name", "profile", "alibi", "image_id"), path)
        if suspect["id"] in suspect_ids:
            raise CaseError("Suspect IDs must be unique.", path=path+".id")
        suspect_ids.add(suspect["id"])
        image_id = suspect["image_id"]
        if image_id not in SUSPECT_IMAGE_IDS:
            raise CaseError("Invalid suspect image ID.", path=path+".image_id")
        if image_id in portraits:
            raise CaseError("Suspect portraits must be unique.", path=path+".image_id")
        portraits.add(image_id)

    clue_ids = set()
    images = set()
    for i, clue in enumerate(data["clues"]):
        path = f"clues.{i}"
        check(isinstance(clue, dict), f"{path}: expected object, got {kind(clue)}")
        validate_text_fields(clue, ("id", "name", "description", "location", "observation",
                                    "relevance", "image_id"), path)
        if clue["id"] in clue_ids:
            raise CaseError("Clue IDs must be unique.", path=path+".id")
        clue_ids.add(clue["id"])
        image_id = clue["image_id"]
        if not defer_evidence_images:
            if image_id not in EVIDENCE_IMAGE_IDS:
                raise CaseError("Invalid evidence image ID.", path=path+".image_id")
            if image_id in images:
                raise CaseError("Evidence image must be unique.", path=path+".image_id")
        images.add(image_id)

    solution = data["solution"]
    check(isinstance(solution, dict), f"solution: expected object, got {kind(solution)}")
    validate_text_fields(solution, ("culprit_id", "explanation"), "solution")
    if solution["culprit_id"] not in suspect_ids:
        raise CaseError("The solution references an unknown culprit.", path="solution.culprit_id")
    check("evidence_ids" in solution, "solution.evidence_ids: missing required field")
    refs(solution["evidence_ids"], clue_ids, True, path="solution.evidence_ids", target="clue")
    return data


MIN_TIMELINE_EVENTS = 3
EMOTIONS = ("neutral", "nervous", "confident", "angry", "sad", "surprised")
CASE_KEYS = {"title", "introduction", "crime_scene_description", "victim", "suspects", "clues", "solution"}
TRUTH = "crime motive location geographical_setting time_of_death actual_sequence victim_history"
SOLUTION_KEYS = (*TRUTH.split(), "culprit_id", "explanation", "evidence_ids", "year",
                 "death_event_id", "timeline", "people", "links")
PERSON = "occupation personality relationship actual_whereabouts knowledge lies concealed_information explanation"
EVENT = "id time location description participant_ids witness_ids"
OPTION = "id question answer emotion"


# Unknown JSON keys and reviewer paths can themselves contain private prose.
SCHEMA_FIELDS = (CASE_KEYS | set((TRUTH+" "+PERSON+" "+EVENT+" "+OPTION).split())
                 | set(PUBLIC_VICTIM_FIELDS + PUBLIC_SUSPECT_FIELDS + PUBLIC_CLUE_FIELDS)
                 | set("year death_event_id timeline people links age gender additional_details rounds "
                       "culprit_id explanation evidence_ids event_ids suspect_ids verdict issues "
                       "question_ids support severity path reason fix".split()))


def safe_segment(key):
    return key in SCHEMA_FIELDS or re.fullmatch(r"(?:suspect|clue)_[1-5]|[0-9]{1,2}", key)


def strict_json(raw):
    # The JSON decoder calls hooks bottom-up. Recover the containing path only
    # on a policy violation, without echoing keys outside the schema.
    failures = {}

    def invalid(reason):
        marker = object()
        failures[marker] = reason
        return marker

    def distinct(pairs):
        result = {}
        for i, (key, value) in enumerate(pairs):
            if key in result:
                return invalid(f"duplicate key at member index {i}")
            result[key] = value
        return result

    def locate_error(obj, path):
        if isinstance(obj, dict):
            for i, (key, value) in enumerate(obj.items()):
                segment = key if safe_segment(key) else f"[member {i}]"
                locate_error(value, f"{path}.{segment}")
        elif isinstance(obj, list):
            for i, value in enumerate(obj):
                locate_error(value, f"{path}.{i}")
        elif obj in failures:
            raise CaseError(f"{path}: {failures[obj]}")

    obj = json.loads(raw, object_pairs_hook=distinct,
                     parse_constant=lambda _: invalid("non-finite number prohibited"),
                     parse_float=lambda _: invalid("fractional or exponential number prohibited"))
    if failures:
        locate_error(obj, "JSON")
    # Reject lone surrogate escapes before DB storage or provider reuse.
    json.dumps(obj, ensure_ascii=False).encode()
    return obj


def exact(obj, keys, path):
    """Expected keys must be schema-controlled. Never echo arbitrary input keys."""
    check(type(obj) is dict, f"{path}: expected object, got {kind(obj)}")
    expected = set(keys)
    missing = expected - obj.keys()
    extras = [f"{i} ({key})" if safe_segment(key) else str(i)
              for i, key in enumerate(obj) if key not in expected]
    problems = []
    if missing:
        problems.append("missing required fields " + ", ".join(sorted(missing)))
    if extras:
        problems.append("unexpected fields at member indices " + ", ".join(extras[:10]))
    if problems:
        raise CaseError(f"{path}: " + "; ".join(problems))


def refs(ids, allowed, required=False, *, path, target):
    check(isinstance(ids, list), f"{path}: expected array, got {kind(ids)}")
    check(ids or not required, f"{path}: at least one {target} reference required")
    seen = set()
    for i, key in enumerate(ids):
        item = f"{path}.{i}"
        if path == "solution.evidence_ids" and (not isinstance(key, str) or key not in allowed):
            detail = "unknown clue reference" if isinstance(key, str) else f"expected string, got {kind(key)}"
            raise CaseError("The solution references an unknown clue.", path=item, detail=detail)
        check(isinstance(key, str), f"{item}: expected string, got {kind(key)}")
        check(key in allowed, f"{item}: unknown {target} reference")
        if key in seen and path == "solution.evidence_ids":
            raise CaseError("Supporting evidence IDs must be unique.", path=item)
        check(key not in seen, f"{item}: duplicate {target} reference")
        seen.add(key)


def timeline(solution, roster):
    events = solution["timeline"]
    array(events, "solution.timeline", MIN_TIMELINE_EVENTS, MAX_TIMELINE_EVENTS)
    positions = {}
    by_id = {}
    previous = None
    for i, event in enumerate(events):
        path = f"solution.timeline.{i}"
        exact(event, EVENT.split(), path)
        validate_text_fields(event, ("id", "time", "location", "description"), path)
        expected = f"event_{i+1:03d}"
        check(event["id"] == expected, f"{path}.id: expected sequential ID {expected}")
        by_id[expected] = event
        instant = parse_timestamp(event["time"], "time", [])
        check(instant is not None, f"{path}.time: expected valid YYYY-MM-DDTHH:MM:SS")
        check(instant.year == solution["year"], f"{path}.time: year differs from solution.year")
        check(not previous or instant >= previous, f"{path}.time: precedes previous confirmed event")
        previous = instant
        refs(event["participant_ids"], roster | {"victim"}, True,
             path=path+".participant_ids", target="character")
        refs(event["witness_ids"], roster, path=path+".witness_ids", target="suspect")
        place = " ".join(event["location"].casefold().split())
        for group in ("participant_ids", "witness_ids"):
            for n, person in enumerate(event[group]):
                prior, source = positions.setdefault((person, instant), (place, path))
                check(prior == place, f"{path}.{group}.{n}: confirmed location conflicts with "
                                      f"{source}.location at the same time")
    death = solution["death_event_id"]
    validate_text_fields(solution, ("death_event_id",), "solution")
    check(death in by_id, "solution.death_event_id: unknown timeline event reference")
    event = by_id[death]
    path = f"solution.timeline.{list(by_id).index(death)}"
    check("victim" in event["participant_ids"], f"{path}.participant_ids: death event must include victim")
    check(event["time"] == solution["time_of_death"], f"{path}.time: differs from solution.time_of_death")
    return by_id


def check_disclosures(case, *, alibi_issues=None):
    """Identify copied fields without including either passage in diagnostics."""
    solution = case["solution"]
    visible = {k: case[k] for k in ("title", "introduction", "crime_scene_description")}
    visible.update({f"victim.{k}": case["victim"][k] for k in PUBLIC_VICTIM_FIELDS})
    for group, fields in (("suspects", PUBLIC_SUSPECT_FIELDS), ("clues", PUBLIC_CLUE_FIELDS)):
        for i, obj in enumerate(case[group]):
            visible.update({f"{group}.{i}.{k}": obj[k] for k in fields})
    hidden = {f"solution.{k}": solution[k] for k in ("actual_sequence", "explanation")}
    alibis = {f"suspects.{i}.alibi": person["id"] for i, person in enumerate(case["suspects"])}
    alibi_secrets = {"solution.culprit_id": solution["culprit_id"]}
    answer_owners = {}
    for sid, person in solution["people"].items():
        base = f"solution.people.{sid}"
        for field in ("concealed_information", "explanation"):
            alibi_secrets[base+"."+field] = person[field]
        visible[base+".additional_details"] = person["additional_details"]
        for r, row in enumerate(person["rounds"]):
            for n, item in enumerate(row):
                path = f"{base}.rounds.{r}.{n}"
                visible[path+".question"] = item["question"]
                hidden[path+".answer"] = item["answer"]
                answer_owners[path+".answer"] = sid
    lines = {path: " ".join(v.casefold().split()) for path, v in visible.items()}
    for source, secret in (hidden | alibi_secrets).items():
        phrase = " ".join(secret.casefold().split())
        # Match a complete phrase even when the surrounding sentence changes punctuation.
        core = phrase.rstrip(".!?").rstrip()
        if source in alibi_secrets and core in {"none", "n/a", "unknown"}:
            continue
        if source.endswith(".answer"):
            reply = core.replace("’", "'")
            # Preserve exact-field checks without banning ordinary replies in prose.
            if len(core.split()) < 2 or reply in {
                "i don't know", "i do not know", "no idea", "i can't remember",
                "i don't remember", "of course", "not sure",
            }:
                core = ""
        embedded = re.compile(r"(?<!\w)" + re.escape(core) + r"(?!\w)") if core else None
        for path, line in lines.items():
            if source in alibi_secrets and path not in alibis:
                continue
            if phrase == line or (embedded and embedded.search(line)):
                # An own-answer overlap may be repetition or a spoiler. Never accept
                # it unchanged. Continue scanning for other, non-repairable leaks.
                if (alibi_issues is not None and path in alibis
                        and answer_owners.get(source) == alibis[path]):
                    alibi_issues[path] = (
                        "Restate only the public alibi without quoting interview answers "
                        "or revealing private discoveries. Preserve the original claim."
                    )
                    continue
                raise CaseError(f"{path}: contains private text from {source}")


def validate_complete(case, config, *, diagnostics=None, allow_alibi_correction=False):
    """Keep server diagnostics separate from the existing correction instructions."""
    validate_case(case, defer_evidence_images=True)
    exact(case, CASE_KEYS, "case")
    solution = case["solution"]
    exact(solution, SOLUTION_KEYS, "solution")
    roster = {p.id for p in config.people}
    array(case["suspects"], "suspects", len(roster), len(roster))
    exact(solution["people"], roster, "solution.people")
    year = solution["year"]
    check(type(year) is int, f"solution.year: expected integer, got {kind(year)}")
    check(1940 <= year <= 1949, "solution.year: outside 1940-1949")
    validate_text_fields(solution, TRUTH.split(), "solution")
    events = timeline(solution, roster)
    for i, clue in enumerate(case["clues"]):
        check(clue["id"] == f"clue_{i+1}", f"clues.{i}.id: expected sequential ID clue_{i+1}")
    exact(solution["links"], (c["id"] for c in case["clues"]), "solution.links")
    issues = {}

    def note(path, reason):
        if diagnostics is not None:
            diagnostics.setdefault(path, []).append(reason)

    def limit(path, value, maximum):
        if not text(value) or len(value.split()) > maximum:
            issues.setdefault(path, f"Require nonempty text of at most {maximum} words.")
            note(path, text_problem(value) or f"expected at most {maximum} words, got {len(value.split())}")

    limit("title", case["title"], 8)
    limit("introduction", case["introduction"], 70)
    limit("crime_scene_description", case["crime_scene_description"], 70)
    limit("victim.profile", case["victim"]["profile"], 45)
    limit("solution.explanation", solution["explanation"], 250)
    years = set(re.findall(r"\b[12]\d{3}\b", case["introduction"]))
    if years != {str(year)}:
        issues["introduction"] = "State only the configured story year in at most 70 words."
        note("introduction", "missing solution.year" if str(year) not in years else "additional year detected")
    names = {case["victim"]["name"].strip().casefold()}
    for i, (suspect, fixed) in enumerate(zip(case["suspects"], config.people)):
        questions = set()
        sid = fixed.id
        check(suspect["id"] == sid, f"suspects.{i}.id: expected {sid} in configured order")
        check(suspect["image_id"] == fixed.image_id, f"suspects.{i}.image_id: wrong portrait for {sid}")
        name = suspect["name"].strip().casefold()
        check(name not in names, f"suspects.{i}.name: duplicates victim or earlier suspect")
        names.add(name)
        person = solution["people"][sid]
        base = f"solution.people.{sid}"
        exact(person, PERSON.split() + ["age", "gender", "additional_details", "rounds"], base)
        check(type(person["age"]) is int, f"{base}.age: expected integer, got {kind(person['age'])}")
        check(person["age"] == fixed.age, f"{base}.age: differs from configured portrait age")
        validate_text_fields(person, ("gender", *PERSON.split()), base)
        check(person["gender"] == fixed.gender, f"{base}.gender: differs from configured portrait gender")
        for field, rule in SUSPECT_TEXT_CONSTRAINTS.items():
            private = field == "additional_details"
            value = (person if private else suspect)[field]
            if (
                not text(value)
                or len(value.split()) > rule.max_words
                or len(value) > rule.max_characters
            ):
                path = (base if private else f"suspects.{i}") + "." + field
                issues[path] = (
                    f"Require nonempty text, at most {rule.max_words} words "
                    f"and {rule.max_characters} characters."
                )
                note(path, text_problem(value) or
                     f"{issues[path]} Got {len(value.split())} words and {len(value)} characters.")
        rounds = person["rounds"]
        array(rounds, base+".rounds", 3, 3)
        for r, options in enumerate(rounds):
            array(options, f"{base}.rounds.{r}", 3, 3)
            for n, item in enumerate(options):
                path = f"{base}.rounds.{r}.{n}"
                exact(item, OPTION.split(), path)
                expected = f"s{i+1}r{r+1}q{n+1}"
                validate_text_fields(item, ("id",), path)
                check(item["id"] == expected, f"{path}.id: expected question ID {expected}")
                for field in ("question", "answer"):
                    if not text(item[field]):
                        issues[path+"."+field] = "Provide nonempty dialogue."
                        note(path+"."+field, text_problem(item[field]))
                if item["emotion"] not in EMOTIONS:
                    issues[path+".emotion"] = "Use a permitted emotion."
                    note(path+".emotion", text_problem(item["emotion"]) or "unsupported emotion")
                if text(item["question"]):
                    key = " ".join(item["question"].casefold().split()).rstrip("?.!")
                    if key in questions:
                        issues[path+".question"] = "Replace duplicate question with a distinct one."
                        note(path+".question", "duplicates an earlier normalized question")
                    questions.add(key)
    used_image_ids = set()
    for i, clue in enumerate(case["clues"]):
        image_id = clue["image_id"]
        image_path = f"clues.{i}.image_id"
        description_path = f"clues.{i}.description"
        problem = None
        if image_id not in EVIDENCE_IMAGE_IDS:
            problem = "unknown catalogue ID"
        elif image_id not in config.art.evidence_image_ids:
            problem = "outside assigned artwork pool"
        elif image_id in used_image_ids:
            problem = "duplicate evidence image"
        if problem:
            issues[image_path] = "Select an unused evidence image ID from the assigned artwork pool that fits this clue."
            issues[description_path] = "Copy the replacement artwork's description exactly."
            note(image_path, problem)
            note(description_path, "companion description required for replacement image")
        else:
            used_image_ids.add(image_id)

        base = f"solution.links.clue_{i+1}"
        link = solution["links"][clue["id"]]
        exact(link, ("event_ids", "suspect_ids"), base)
        refs(link["event_ids"], events, True, path=base+".event_ids", target="event")
        refs(link["suspect_ids"], roster, path=base+".suspect_ids", target="suspect")
        for key, maximum in dict(
            name=6, location=10, description=25, observation=25, relevance=25
        ).items():
            limit(f"clues.{i}.{key}", clue[key], maximum)
        if not problem and clue["description"] != EVIDENCE_IMAGE_CATALOGUE[image_id]["description"]:
            issues[description_path] = "Copy the selected artwork description exactly."
            note(description_path, "differs from catalogue description")
    if not issues:
        check_disclosures(case, alibi_issues=issues if allow_alibi_correction else None)
        for path in issues:
            note(path, "alibi contains a private answer from the same suspect")
    return issues
