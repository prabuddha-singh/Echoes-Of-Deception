"""Evaluate full generator JSON or emit only the player-visible fields."""

import argparse
import json
import re
from pathlib import Path

from detective import caseConstraints as rules


HEADER = ("title", "introduction", "crime_scene_description")
PUBLIC = {
    "victim": rules.PUBLIC_VICTIM_FIELDS,
    "suspects": rules.PUBLIC_SUSPECT_FIELDS,
    "clues": rules.PUBLIC_CLUE_FIELDS,
}
LIMITS = {
    "title": 8, "introduction": 70, "crime_scene_description": 70,
    "victim.profile": 45, "suspects.profile": 45, "suspects.alibi": 35,
    "clues.name": 6, "clues.location": 10, "clues.description": 25,
    "clues.observation": 25, "clues.relevance": 25, "solution.explanation": 250,
}
MODERN = re.compile(
    r"\b(?:smartphones?|(?:mobile|cell)[ -]?phones?|modern computers?|digital records?|"
    r"DNA profil(?:ing|es?)|GPS|internet|CCTV|modern surveillance|electronic keycards?|"
    r"emails?|wi-?fi|laptops?)\b", re.I
)


def evaluate(data):
    """Collect independent errors without relying on Django's fail-fast view."""
    findings = []

    def issue(path, code, detail, severity="error"):
        findings.append(dict(path=path, code=code, detail=detail, severity=severity))

    def fields(obj, path, required, group="", containers=()):
        if not isinstance(obj, dict):
            issue(path, "type", "Expected an object")
            return {}
        for key in obj.keys() - set(required):
            issue(f"{path}.{key}", "unexpected", "Unexpected field")
        valid = {}
        for key in required:
            here = f"{path}.{key}"
            if key not in obj:
                issue(here, "missing", "Required field absent")
                continue
            if key in containers:
                continue
            value = obj[key]
            if not isinstance(value, str) or not value.strip():
                issue(here, "text", "Expected nonempty text")
                continue
            valid[key] = value
            limit = LIMITS.get(f"{group}.{key}" if group else key)
            if limit and len(value.split()) > limit:
                issue(here, "words", f"{len(value.split())} words exceeds {limit}")
            if key == "title" and len(value) > 255:
                issue(here, "title_length", "Title exceeds 255 characters")
            if key not in ("id", "image_id", "culprit_id") and MODERN.search(value):
                issue(here, "modern_term", "Review possible modern terminology", "warning")
        return valid

    def image(row, path, allowed):
        if "image_id" in row and row["image_id"] not in allowed:
            issue(path + ".image_id", "image", "Unapproved image identifier")

    def unique(value, seen, path):
        if value is None:
            return
        if value in seen:
            issue(path, "duplicate", "Repeated identifier")
        seen.add(value)

    containers = (*PUBLIC, "solution")
    fields(data, "$", (*HEADER, *containers), containers=containers)
    if isinstance(data, dict):
        if "victim" in data:
            victim = fields(data["victim"], "$.victim", PUBLIC["victim"], "victim")
            image(victim, "$.victim", rules.VICTIM_IMAGE_IDS)

        ids = {"suspects": set(), "clues": set()}
        image_ids = {"suspects": set(), "clues": set()}
        evidence = {}
        for group, minimum, maximum, images in (
            ("suspects", rules.MIN_SUSPECTS, rules.MAX_SUSPECTS, rules.SUSPECT_IMAGE_IDS),
            ("clues", rules.EVIDENCE_COUNT, rules.EVIDENCE_COUNT, rules.EVIDENCE_IMAGE_IDS),
        ):
            if group not in data:
                continue
            rows = data[group]
            if not isinstance(rows, list):
                issue(f"$.{group}", "type", "Expected an array")
                continue
            if not minimum <= len(rows) <= maximum:
                expected = str(minimum) if minimum == maximum else f"{minimum} to {maximum}"
                issue(f"$.{group}", "count", f"Expected {expected} entries")
            for index, obj in enumerate(rows):
                path = f"$.{group}[{index}]"
                row = fields(obj, path, PUBLIC[group], group)
                unique(row.get("id"), ids[group], path + ".id")
                image(row, path, images)
                unique(row.get("image_id"), image_ids[group], path + ".image_id")
                if group == "clues" and len(row) == len(PUBLIC[group]):
                    content = tuple(row[k] for k in PUBLIC[group] if k not in ("id", "image_id"))
                    if content in evidence:
                        issue(path, "duplicate_content", f"Same evidence text as {evidence[content]}")
                    evidence[content] = path

        if "solution" in data:
            solution = data["solution"]
            row = fields(solution, "$.solution", ("culprit_id", "explanation", "evidence_ids"),
                         "solution", ("evidence_ids",))
            if "culprit_id" in row and row["culprit_id"] not in ids["suspects"]:
                issue("$.solution.culprit_id", "reference", "Unknown suspect")
            if isinstance(solution, dict) and "evidence_ids" in solution:
                refs = solution["evidence_ids"]
                if not isinstance(refs, list) or not refs:
                    issue("$.solution.evidence_ids", "type", "Expected a nonempty array")
                else:
                    seen = set()
                    for index, ref in enumerate(refs):
                        path = f"$.solution.evidence_ids[{index}]"
                        if not isinstance(ref, str) or ref not in ids["clues"]:
                            issue(path, "reference", "Invalid evidence reference")
                        else:
                            unique(ref, seen, path)

    findings.sort(key=lambda item: (item["path"], item["code"]))
    failed = any(item["severity"] == "error" for item in findings)
    return {"structural_status": "fail" if failed else "pass", "findings": findings}


def blind_input(data):
    """Project a fresh public copy. Never forward source objects or diagnostics."""
    def project(obj, keys):
        if not isinstance(obj, dict):
            raise ValueError("Invalid public object")
        result = {}
        for key in keys:
            value = obj.get(key)
            if not isinstance(value, str) or not value.strip():
                raise ValueError("Invalid public text")
            result[key] = value
        return result

    result = project(data, HEADER)
    result["victim"] = project(data.get("victim"), PUBLIC["victim"])
    for group in ("suspects", "clues"):
        rows = data.get(group)
        if not isinstance(rows, list):
            raise ValueError("Invalid public array")
        result[group] = [project(row, PUBLIC[group]) for row in rows]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--blind", action="store_true", help="Export one public case only")
    args = parser.parse_args()
    if args.blind and len(args.files) != 1:
        parser.error("Blind export requires exactly one file")
    reports = []
    for path in args.files:
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
            if args.blind:
                print(json.dumps(blind_input(data), indent=2))
                return 0
            report = evaluate(data)
        except (OSError, ValueError, RecursionError):
            if args.blind:
                parser.error("Cannot export public case")
            report = {"structural_status": "fail", "findings": [
                {"path": "$", "severity": "error", "code": "input",
                 "detail": "Unreadable file or invalid JSON"}
            ]}
        reports.append({"file": str(path), **report})
    print(json.dumps(reports, indent=2))
    return int(any(report["structural_status"] == "fail" for report in reports))


if __name__ == "__main__":
    raise SystemExit(main())
