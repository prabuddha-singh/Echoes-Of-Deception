"""Offline structural regressions for the intermediate investigation facts."""
import json
import sys
from copy import deepcopy
from dataclasses import fields, replace
from unittest import TestCase

from .canonical_test_fixture import ARTWORK, NARRATIVE, mystery_fixture
from .generation.canonical import CanonicalMystery, CanonicalParseError
from .generation.canonical_validator import validate_canonical_mystery
from .generation.fact_draft import (
    EvidenceDraft, FactDraft, InvestigationFactDraft, PublicDisclosureDestination,
    RedHerringDraft, SolutionFactMapping,
)
from .generation.fact_draft_validator import validate_fact_draft
from .test_narrative_draft import gallery_draft


def gallery_facts(narrative):
    """Invert canonical delivery and knowledge lists without inferring new links."""
    case = mystery_fixture()
    disclosure = case.public_fact_disclosure
    routes = {fact.id: [] for fact in case.facts}

    def add_routes(section, target, ids):
        for fact_id in ids:
            routes[fact_id].append(PublicDisclosureDestination(section, target))

    add_routes("introduction", "case_file", disclosure.introduction_fact_ids)
    add_routes("crime_scene", "case_file", disclosure.crime_scene_fact_ids)
    add_routes("victim_background", "victim", disclosure.victim_background_fact_ids)
    for suspect_id, sections in disclosure.suspect_disclosures.items():
        add_routes("suspect_profile", suspect_id, sections.profile_fact_ids)
        add_routes("suspect_alibi", suspect_id, sections.alibi_fact_ids)
        add_routes("suspect_additional_details", suspect_id, sections.additional_details_fact_ids)
    for item in case.evidence:
        add_routes("evidence", item.id, item.disclosed_fact_ids)

    facts = []
    for fact in case.facts:
        knowers = [s.id for s in case.suspects if fact.id in s.knowledge_fact_ids]
        facts.append(FactDraft(**vars(fact), known_by_suspect_ids=knowers,
                               public_destinations=routes[fact.id]))

    solution = case.solution_requirements
    by_statement = {fact.statement: fact.id for fact in facts}
    return InvestigationFactDraft(
        evidence=[EvidenceDraft(**{f.name: getattr(item, f.name) for f in fields(EvidenceDraft)})
                  for item in case.evidence],
        facts=facts,
        red_herrings=[RedHerringDraft(**vars(item)) for item in case.red_herrings],
        solution_mapping=SolutionFactMapping(
            solution.required_fact_ids, solution.supporting_fact_ids, solution.suspect_exclusion_facts,
            [[by_statement[text]] for text in narrative.solution.decisive_observations],
        ),
    )


class FactParsingTests(TestCase):
    def setUp(self):
        self.draft = gallery_facts(gallery_draft())

    def test_dictionary_and_json(self):
        payload = self.draft.to_dict()
        raw = self.draft.to_json()
        self.assertEqual(json.loads(raw), payload)
        self.assertIn("Noël", raw)
        for rebuilt in (InvestigationFactDraft.from_dict(payload), InvestigationFactDraft.from_json(raw)):
            self.assertEqual(rebuilt, self.draft)
            self.assertEqual(rebuilt.to_dict(), payload)
            self.assertIsInstance(rebuilt.evidence[0], EvidenceDraft)
            self.assertIsInstance(rebuilt.facts[0], FactDraft)
            self.assertIsInstance(rebuilt.facts[0].public_destinations[0], PublicDisclosureDestination)
            self.assertIsInstance(rebuilt.solution_mapping, SolutionFactMapping)
            self.assertIsInstance(rebuilt.red_herrings[0], RedHerringDraft)

    def test_required_and_unexpected_fields(self):
        for key in self.draft.to_dict():
            with self.subTest(key=key):
                payload = self.draft.to_dict()
                del payload[key]
                with self.assertRaises(CanonicalParseError) as caught:
                    InvestigationFactDraft.from_dict(payload)
                self.assertEqual(str(caught.exception), f"investigation: Missing required fields ['{key}'].")
        payload = self.draft.to_dict()
        payload["facts"][0]["public_destinations"][0]["extra"] = 1
        with self.assertRaises(CanonicalParseError) as caught:
            InvestigationFactDraft.from_dict(payload)
        self.assertEqual(str(caught.exception),
                         "investigation.facts[0].public_destinations[0]: Unexpected fields ['extra'].")

    def test_nested_type_errors(self):
        for field, value, diagnostic in [
            ("statement", True, "statement: Expected str, received bool."),
            ("known_by_suspect_ids", {}, "known_by_suspect_ids: Expected list, received dict."),
            ("public_destinations", [None],
             "public_destinations[0]: Expected object for PublicDisclosureDestination, received NoneType."),
        ]:
            with self.subTest(field=field):
                payload = self.draft.to_dict()
                payload["facts"][0][field] = value
                with self.assertRaises(CanonicalParseError) as caught:
                    InvestigationFactDraft.from_dict(payload)
                self.assertEqual(str(caught.exception), "investigation.facts[0]." + diagnostic)

    def test_decoder_errors(self):
        for raw, message in [
            ('{"facts":[],"facts":[]}', "Duplicate JSON key 'facts'."),
            ('{"facts":[{"id":1,"id":2}]}', "Duplicate JSON key 'id'."),
            ("{", "Invalid JSON at line 1, column 2"),
            (None, "JSON input must be a string."),
            *((token, f"Invalid JSON constant '{token}'.") for token in ("NaN", "Infinity", "-Infinity")),
        ]:
            with self.subTest(raw=raw):
                with self.assertRaises(CanonicalParseError) as caught:
                    InvestigationFactDraft.from_json(raw)
                self.assertIn(message, str(caught.exception))

    def test_oversized_integer(self):
        limit = sys.get_int_max_str_digits()
        if not limit:
            self.skipTest("Interpreter integer conversion limit disabled")
        with self.assertRaisesRegex(CanonicalParseError, "JSON decoding failed"):
            InvestigationFactDraft.from_json('{"facts":' + "9" * (limit + 1) + "}")

    def test_excessive_nesting_at_decoder(self):
        # On this interpreter the C decoder can exceed sys.getrecursionlimit().
        for parser in (InvestigationFactDraft, CanonicalMystery):
            with self.subTest(parser=parser.__name__):
                with self.assertRaises(CanonicalParseError) as caught:
                    parser.from_json("[" * 5000 + "]" * 5000)
                self.assertIsInstance(caught.exception.__cause__, RecursionError)


class FactValidationTests(TestCase):
    def setUp(self):
        self.narrative = gallery_draft()
        self.draft = gallery_facts(self.narrative)
        self.mapping = self.draft.solution_mapping

    def check(self, *expected, config=NARRATIVE, artwork=ARTWORK):
        result = validate_fact_draft(self.draft, self.narrative, config, artwork)
        self.assertEqual(result.is_valid, not expected, result.errors)
        for diagnostic in expected:
            self.assertIn(diagnostic, result.errors)

    def test_gallery_and_input_preservation(self):
        case = mystery_fixture()
        self.assertEqual(validate_canonical_mystery(case, NARRATIVE, ARTWORK).errors, [])
        self.assertEqual(len(self.draft.evidence), 5)
        for suspect in case.suspects:
            self.assertCountEqual([f.id for f in self.draft.facts if suspect.id in f.known_by_suspect_ids],
                                  suspect.knowledge_fact_ids)
        for clue in case.evidence:
            destination = PublicDisclosureDestination("evidence", clue.id)
            self.assertCountEqual([f.id for f in self.draft.facts if destination in f.public_destinations],
                                  clue.disclosed_fact_ids)
        inputs = self.draft, self.narrative, NARRATIVE, ARTWORK
        before = deepcopy(inputs)
        self.check()
        self.assertEqual(inputs, before)
        self.draft.facts[0].statement = "  " + self.draft.facts[1].statement.upper()
        before = deepcopy(inputs)
        self.check("facts: Duplicate fact statements.")
        self.assertEqual(inputs, before)

    def test_upstream_validation(self):
        self.check("narrative_configuration.year: Invalid year.", config=replace(NARRATIVE, year=1950))
        self.check("artwork_configuration.evidence_image_ids: Expected exactly 28 evidence images.",
                   artwork=replace(ARTWORK, evidence_image_ids=ARTWORK.evidence_image_ids[:-1]))
        self.narrative.timeline[3].event_type = "general"
        self.check("timeline: Expected exactly one death event.")

    def test_malformed_dataclasses_stop_before_reference_checks(self):
        self.draft.facts[0].known_by_suspect_ids = [{}]
        self.draft.facts[1].public_destinations = [None]
        self.mapping.decisive_observation_fact_ids = ["fact_001"]
        self.mapping.suspect_exclusion_facts = []
        self.draft.evidence[0].id = " "
        self.check("investigation.facts[0].known_by_suspect_ids[0]: Expected str, received dict.",
                   "investigation.facts[1].public_destinations[0]: Expected PublicDisclosureDestination.",
                   "investigation.solution_mapping.decisive_observation_fact_ids[0]: Expected list.",
                   "investigation.solution_mapping.suspect_exclusion_facts: Expected dictionary.",
                   "investigation.evidence[0].id: String cannot be empty.")

    def test_evidence_count(self):
        items = self.draft.evidence
        last = items.pop()
        self.check("evidence: Expected 5 items.")
        items.extend([last, replace(last, id="clue_6", image_id="key_02")])
        self.check("evidence: Expected 5 items.")

    def test_sequential_ids(self):
        for field, gap in [("evidence", "clue_7"), ("facts", "fact_099"),
                           ("red_herrings", "invalid")]:
            rows = getattr(self.draft, field)
            if field == "red_herrings":
                rows.append(replace(rows[0], id="red_herring_002"))
            first, second = rows[:2]
            for left, right in [(second, second), (replace(first, id=gap), second), (second, first)]:
                with self.subTest(field=field, ids=(left.id, right.id)):
                    rows[:2] = [left, right]
                    self.check(f"{field}: IDs must be unique, sequential and correctly ordered.")
                    rows[:2] = [first, second]

    def test_evidence_images(self):
        self.assertNotIn("letter_03", ARTWORK.evidence_image_ids)
        for image in ("missing", "letter_03"):
            self.draft.evidence[0].image_id = image
            self.check(f"evidence.image_ids: Unknown ID '{image}'.")
        self.draft.evidence[0].image_id = self.draft.evidence[1].image_id
        self.check("evidence.image_ids: Duplicate references.")

    def test_reference_lists(self):
        for collection, field, valid in [
            ("evidence", "related_event_ids", "event_001"),
            ("evidence", "related_suspect_ids", "suspect_1"),
            ("facts", "related_event_ids", "event_001"),
            ("facts", "related_suspect_ids", "suspect_1"),
            ("facts", "known_by_suspect_ids", "suspect_1"),
        ]:
            row = getattr(self.draft, collection)[0]
            original = getattr(row, field)
            with self.subTest(collection=collection, field=field):
                path = f"{collection}[{row.id}].{field}"
                setattr(row, field, ["absent"])
                self.check(f"{path}: Unknown ID 'absent'.")
                setattr(row, field, [valid, valid])
                self.check(f"{path}: Duplicate references.")
                setattr(row, field, original)

    def test_fact_count_boundaries(self):
        facts = self.draft.facts
        self.assertEqual(len(facts), 12)
        self.check()
        last = facts.pop()
        self.check("facts: Invalid number of canonical facts.")
        facts.append(last)
        # Additional public observations use only text already present in the case.
        case = mystery_fixture()
        for source, item in zip(facts[:5], case.evidence, strict=True):
            for text in (item.physical_description, f"{item.name} was found at {item.location}."):
                facts.append(replace(source, id=f"fact_{len(facts)+1:03}", statement=text))
        for text in (f"{case.victim.name} worked as an auditor.", case.victim.background, case.victim.recent_activities,
                     case.victim.personal_conflicts):
            facts.append(replace(facts[9], id=f"fact_{len(facts)+1:03}", statement=text,
                                 public_destinations=[PublicDisclosureDestination("victim_background", "victim")]))
        extra = facts.pop()
        self.assertEqual(len(facts), 25)
        self.check()
        facts.append(extra)
        self.check("facts: Invalid number of canonical facts.")

    def test_source_ids_and_stages(self):
        for index, kind in [(0, "evidence"), (5, "suspect"), (9, "victim"), (10, "timeline")]:
            fact = self.draft.facts[index]
            self.assertEqual(fact.source_type, kind)
            original = fact.source_id
            fact.source_id = "absent"
            self.check(f"facts[{fact.id}].source_id: Invalid source ID.")
            fact.source_id = original
        self.draft.facts[0].source_type = "rumour"
        self.check("facts[fact_001].source_type: Invalid source type.")
        self.draft.facts[0].source_type = "evidence"
        self.draft.facts[0].disclosure_stage = "later"
        self.check("facts[fact_001].disclosure_stage: Invalid stage.")

    def test_source_knowledge(self):
        fact = self.draft.facts[6]
        fact.known_by_suspect_ids.clear()
        self.check("facts[fact_007]: Interrogation fact must be known by at least one suspect.",
                   "facts[fact_007]: Source suspect must know this fact.")
        fact.source_id = "suspect_1"
        fact.known_by_suspect_ids = ["suspect_2"]
        self.check("facts[fact_007]: Source suspect must know this fact.")

    def test_public_sections_and_targets(self):
        fact = self.draft.facts[10]
        path = "facts[fact_011].public_destinations"
        for section, target in [
            ("introduction", "case_file"), ("crime_scene", "case_file"),
            ("victim_background", "victim"), ("evidence", "clue_5"),
            ("suspect_profile", "suspect_3"), ("suspect_alibi", "suspect_3"),
            ("suspect_additional_details", "suspect_3"),
        ]:
            with self.subTest(section=section):
                fact.public_destinations = [PublicDisclosureDestination(section, target)]
                self.check()
                fact.public_destinations[0].target_id = "absent"
                self.check(f"{path}: Invalid target 'absent' for section '{section}'.")
        fact.public_destinations = [PublicDisclosureDestination("notes", "case_file")]
        self.check(f"{path}: Unknown section 'notes'.")

    def test_destination_multiplicity(self):
        routes = self.draft.facts[10].public_destinations
        routes.append(PublicDisclosureDestination("suspect_profile", "suspect_3"))
        self.check()
        routes.append(deepcopy(routes[0]))
        self.check("facts[fact_011].public_destinations: Duplicate destination ('crime_scene', 'case_file').")
        routes.clear()
        self.check("facts[fact_011].public_destinations: Case-file facts require at least one public destination.")

    def test_private_and_interrogation_leakage(self):
        for index in (6, 11):
            fact = self.draft.facts[index]
            fact.public_destinations.append(PublicDisclosureDestination("introduction", "case_file"))
            self.check(f"facts[{fact.id}].public_destinations: Non-public facts cannot have public disclosure destinations.")
            fact.public_destinations.clear()

    def test_source_destination_and_evidence_coverage(self):
        self.draft.facts[1].public_destinations[0].target_id = "clue_1"
        missing = "facts[fact_002].public_destinations: Missing source evidence destination 'clue_2'."
        self.check(missing, "evidence[clue_2]: Must disclose at least one public fact.")
        # Coverage by another public fact cannot replace the source's own disclosure.
        self.draft.facts[10].public_destinations.append(PublicDisclosureDestination("evidence", "clue_2"))
        self.check(missing)

    def test_red_herring_count_boundaries(self):
        rows = self.draft.red_herrings
        self.assertEqual(len(rows), 1)
        self.check()
        first = rows.pop()
        self.check("red_herrings: Invalid number of red herrings.")
        # Only the ID varies here to isolate the collection size rule.
        rows.extend(replace(first, id=f"red_herring_{n:03}") for n in range(1, 4))
        self.check()
        rows.append(replace(first, id="red_herring_004"))
        self.check("red_herrings: Invalid number of red herrings.")

    def test_red_herring_targets_and_overlap(self):
        row = self.draft.red_herrings[0]
        row.resolving_fact_ids.append(row.misleading_fact_ids[0])
        self.check("red_herrings[red_herring_001]: Misleading and resolving facts must not overlap.")
        row.resolving_fact_ids.pop()
        for suspect in (NARRATIVE.culprit_id, "suspect_9"):
            row.suspect_id = suspect
            self.check("red_herrings[red_herring_001]: Must concern an innocent suspect.")

    def test_discoverable_reference_lists(self):
        row = self.draft.red_herrings[0]
        for path, ids in [
            ("red_herrings[red_herring_001].misleading_fact_ids", row.misleading_fact_ids),
            ("red_herrings[red_herring_001].resolving_fact_ids", row.resolving_fact_ids),
            ("solution_mapping.suspect_exclusion_facts[suspect_2]", self.mapping.suspect_exclusion_facts["suspect_2"]),
            ("solution_mapping.required_fact_ids", self.mapping.required_fact_ids),
        ]:
            original = ids.copy()
            for values, message in [
                ([], "At least one reference is required."),
                (["fact_999"], "Unknown ID 'fact_999'."),
                (["fact_012"], "Unknown ID 'fact_012'."),
                ([original[0], original[0]], "Duplicate references."),
            ]:
                with self.subTest(path=path, values=values):
                    ids[:] = values
                    self.check(f"{path}: {message}")
                    ids[:] = original

    def test_required_counts(self):
        original = self.mapping.required_fact_ids
        self.assertEqual(len(original), 6)
        self.check()
        for count in (2, 3, 7):
            # Structural boundary probe with the same six observation slots.
            required = (original[3:] + original[:3] + ["fact_006"])[:count]
            self.mapping.required_fact_ids = required
            self.mapping.decisive_observation_fact_ids = [[required[i % count]] for i in range(6)]
            if count == 7:
                self.mapping.decisive_observation_fact_ids[-1].append(required[-1])
            if count == 3:
                self.check()
            else:
                self.check("solution_mapping.required_fact_ids: Invalid number of required facts.")

    def test_required_interrogation(self):
        required = self.mapping.required_fact_ids[:3]
        self.mapping.required_fact_ids = required
        self.mapping.decisive_observation_fact_ids = [[key] for key in required * 2]
        self.check("solution_mapping: At least one required fact must come from interrogation.")

    def test_supporting_facts(self):
        self.mapping.supporting_fact_ids = ["fact_012"]
        self.check()
        self.mapping.supporting_fact_ids = ["fact_999"]
        self.check("solution_mapping.supporting_fact_ids: Unknown ID 'fact_999'.")
        self.mapping.supporting_fact_ids = ["fact_001"]
        self.check("solution_mapping: Required and supporting facts must not overlap.")

    def test_exclusion_keys(self):
        exclusions = self.mapping.suspect_exclusion_facts
        diagnostic = "solution_mapping.suspect_exclusion_facts: Must cover exactly every innocent suspect."
        for key in (NARRATIVE.culprit_id, "suspect_9"):
            exclusions[key] = ["fact_004"]
            self.check(diagnostic)
            del exclusions[key]
        del exclusions["suspect_2"]
        self.check(diagnostic)

    def test_observation_count_and_sharing(self):
        rows = self.mapping.decisive_observation_fact_ids
        self.assertEqual(len(rows), len(self.narrative.solution.decisive_observations))
        rows[0].extend(rows[-1])
        self.check()
        diagnostic = "solution_mapping.decisive_observation_fact_ids: Expected 6 mappings."
        last = rows.pop()
        self.check(diagnostic)
        rows.extend([last, last.copy()])
        self.check(diagnostic)

    def test_observation_references_and_coverage(self):
        rows = self.mapping.decisive_observation_fact_ids
        path = "solution_mapping.decisive_observation_fact_ids[0]"
        rows[0] = []
        self.check(f"{path}: At least one reference is required.")
        rows[0] = ["fact_003"]
        self.check(f"{path}: Unknown ID 'fact_003'.")
        rows[0] = ["fact_001", "fact_001"]
        self.check(f"{path}: Duplicate references.")
        rows[0] = rows[1].copy()
        self.check("solution_mapping: Decisive observation mappings must cover exactly the required facts.")

    def test_timeline_source_projection(self):
        # Compare two possible projections. The draft has no event-side fact list.
        source = self.draft.facts[10]
        source.related_event_ids.clear()
        self.check()
        case = mystery_fixture()
        case.facts[10].related_event_ids.clear()
        for event in case.timeline:
            event.related_fact_ids = [f.id for f in self.draft.facts if event.id in f.related_event_ids]
        result = validate_canonical_mystery(case, NARRATIVE, ARTWORK)
        self.assertEqual(result.errors, [
            "fact_011: Source timeline event 'event_005' does not reference this fact."
        ])
        event = next(event for event in case.timeline if event.id == source.source_id)
        event.related_fact_ids.append(source.id)
        self.assertEqual(validate_canonical_mystery(case, NARRATIVE, ARTWORK).errors, [])
