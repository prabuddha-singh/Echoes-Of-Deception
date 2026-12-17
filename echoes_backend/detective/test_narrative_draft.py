"""Offline regression tests for the private narrative draft stage."""
import json
import sys
from dataclasses import fields, replace
from random import Random
from unittest import TestCase

from .canonical_test_fixture import ARTWORK, NARRATIVE, mystery_fixture
from .generation.canonical import CanonicalParseError
from .generation.narrative_draft import (
    CrimeDraft, NarrativeDraft, SolutionDraft, SuspectDraft,
    SuspectExclusionDraft, TimelineEventDraft, VictimDraft,
)
from .generation.narrative_draft_validator import validate_narrative_draft
from .generation.suspect_configuration import (
    SuspectConfigurationError, generate_suspect_configurations,
)


def gallery_draft():
    case = mystery_fixture()
    crime = case.crime
    solution = case.solution_requirements
    statements = {fact.id: fact.statement for fact in case.facts}
    herring = case.red_herrings[0]

    def project(kind, source):
        return kind(**{field.name: getattr(source, field.name) for field in fields(kind)})

    exclusions = []
    for suspect in case.suspects:
        if suspect.id == crime.culprit_id:
            continue
        proof = solution.suspect_exclusion_facts[suspect.id]
        exclusions.append(SuspectExclusionDraft(
            suspect.id,
            herring.suspicious_circumstance if suspect.id == herring.suspect_id else suspect.personal_conflicts,
            herring.innocent_explanation if suspect.id == herring.suspect_id else suspect.actual_whereabouts,
            " ".join(statements[key] for key in proof),
        ))

    return NarrativeDraft(
        title=case.title,
        crime=CrimeDraft(
            crime.geographical_setting, crime.location,
            "Iris wanted to conceal the missing concert receipts.",
            crime.method, crime.time_of_death, crime.actual_sequence,
        ),
        victim=project(VictimDraft, case.victim),
        suspects=[project(SuspectDraft, row) for row in case.suspects],
        timeline=[project(TimelineEventDraft, row) for row in case.timeline],
        solution=SolutionDraft(
            solution.explanation, [statements[key] for key in solution.required_fact_ids],
            exclusions, solution.reasoning_chain,
        ),
    )


class DraftParsingTests(TestCase):
    def test_dictionary_and_json_round_trips(self):
        draft = gallery_draft()
        payload = draft.to_dict()
        raw = draft.to_json()
        self.assertIn("Noël", raw)
        self.assertEqual(json.loads(raw), payload)
        for parsed in (NarrativeDraft.from_dict(payload), NarrativeDraft.from_json(raw)):
            self.assertEqual(parsed, draft)
            self.assertIsInstance(parsed.solution.innocent_suspect_exclusions[0], SuspectExclusionDraft)
            self.assertEqual(parsed.to_dict(), payload)

    def test_missing_and_unexpected_fields(self):
        for nested in (False, True):
            for missing in (False, True):
                with self.subTest(nested=nested, missing=missing):
                    payload = gallery_draft().to_dict()
                    target = payload["timeline"][0] if nested else payload
                    path = "narrative.timeline[0]" if nested else "narrative"
                    if missing:
                        key = "event_type" if nested else "solution"
                        del target[key]
                        message = f"{path}: Missing required fields ['{key}']."
                    else:
                        target["extra"] = True
                        message = f"{path}: Unexpected fields ['extra']."
                    with self.assertRaises(CanonicalParseError) as caught:
                        NarrativeDraft.from_dict(payload)
                    self.assertEqual(str(caught.exception), message)

    def test_incorrect_payload_types(self):
        for key, value, diagnostic in [
            ("title", 7, "title: Expected str, received int."),
            ("victim", dict(gallery_draft().to_dict()["victim"], age=True),
             "victim.age: Expected int, received bool."),
            ("crime", [], "crime: Expected object for CrimeDraft, received list."),
            ("timeline", {}, "timeline: Expected list, received dict."),
            ("suspects", [None], "suspects[0]: Expected object for SuspectDraft, received NoneType."),
        ]:
            with self.subTest(key=key):
                payload = gallery_draft().to_dict()
                payload[key] = value
                with self.assertRaises(CanonicalParseError) as caught:
                    NarrativeDraft.from_dict(payload)
                self.assertEqual(str(caught.exception), "narrative." + diagnostic)

    def test_strict_json(self):
        for raw, diagnostic in [
            ('{"title":1,"title":2}', "Duplicate JSON key 'title'."),
            ('{"crime":{"method":1,"method":2}}', "Duplicate JSON key 'method'."),
            ("{", "Invalid JSON at line 1, column 2"),
            (None, "JSON input must be a string."),
            ("null", "narrative: Expected object for NarrativeDraft"),
            *((token, f"Invalid JSON constant '{token}'.") for token in ("NaN", "Infinity", "-Infinity")),
        ]:
            with self.subTest(raw=raw):
                with self.assertRaises(CanonicalParseError) as caught:
                    NarrativeDraft.from_json(raw)
                self.assertIn(diagnostic, str(caught.exception))

    def test_oversized_integer(self):
        limit = sys.get_int_max_str_digits()
        if not limit:
            self.skipTest("Python integer conversion limit is disabled")
        raw = gallery_draft().to_json().replace('"age": 58', '"age": ' + "9" * (limit + 1))
        with self.assertRaisesRegex(CanonicalParseError, "JSON decoding failed"):
            NarrativeDraft.from_json(raw)

    def test_excessive_nesting_uses_parse_error(self):
        with self.assertRaises(CanonicalParseError):
            NarrativeDraft.from_json("[" * 5000 + "]" * 5000)


class DraftValidationTests(TestCase):
    def setUp(self):
        self.draft = gallery_draft()

    def check(self, *messages, config=NARRATIVE):
        result = validate_narrative_draft(self.draft, config)
        self.assertCountEqual(result.errors, messages)
        self.assertEqual(result.is_valid, not messages)

    def test_gallery_duet(self):
        self.check()

    def test_suspect_count(self):
        self.check("suspects: Expected 4 suspects, received 3.",
                   "suspects: Suspect IDs must be unique, sequential and correctly ordered.",
                   "solution.innocent_suspect_exclusions: Must contain exactly every innocent suspect.",
                   config=replace(NARRATIVE, suspect_count=4))

    def test_suspect_ids_and_order(self):
        for ids in [(1, 1, 3), (1, 2, 4), (2, 1, 3)]:
            with self.subTest(ids=ids):
                draft = gallery_draft()
                for suspect, number in zip(draft.suspects, ids):
                    suspect.id = f"suspect_{number}"
                result = validate_narrative_draft(draft, NARRATIVE)
                self.assertIn("suspects: Suspect IDs must be unique, sequential and correctly ordered.", result.errors)

    def test_normalized_names(self):
        suspect = self.draft.suspects[0]
        suspect.name = "  " + self.draft.suspects[2].name.upper()
        self.check("suspects: Duplicate suspect names.")
        suspect.name = self.draft.victim.name.upper() + " "
        self.check("suspects: A suspect cannot share the victim's name.")

    def test_victim_age_and_gender(self):
        for age in (17, 121):
            self.draft.victim.age = age
            self.check("victim.age: Expected an age between 18 and 120.")
        for age in (18, 120):
            self.draft.victim.age = age
            self.check()
        self.draft.victim.gender = "unknown"
        self.check("victim.gender: Invalid gender.")

    def test_timeline_sizes_and_simultaneous_events(self):
        timeline = self.draft.timeline
        last = timeline.pop()
        self.check("timeline: Invalid number of events.")
        timeline.extend(replace(last, id=f"event_{n:03}") for n in range(5, 13))
        self.check()
        timeline.append(replace(last, id="event_013"))
        self.check("timeline: Invalid number of events.")

    def test_event_ids(self):
        for identifier in ("event_002", "event_006"):
            self.draft.timeline[0].id = identifier
            self.check("timeline: Event IDs must be unique, sequential and correctly ordered.")

    def test_timestamp_formats_and_year(self):
        event = self.draft.timeline[0]
        for value, diagnostic in [
            ("1946-02-30T19:30:00", "Invalid timestamp format."),
            ("1946-05-18 19:30:00", "Invalid timestamp format."),
            ("1946-5-18T19:30:00", "Timestamp must use YYYY-MM-DDTHH:MM:SS format."),
            ("1945-05-18T19:30:00", "Expected year 1946, received 1945."),
        ]:
            with self.subTest(value=value):
                event.time = value
                self.check("timeline[event_001].time: " + diagnostic)

    def test_chronology(self):
        self.draft.timeline[1].time = "1946-05-18T19:29:59"
        self.check("timeline[event_002]: Timeline is not chronologically ordered.")

    def test_death_count_and_classification(self):
        death = self.draft.timeline[3]
        death.event_type = "general"
        self.check("timeline: Expected exactly one death event.")
        death.event_type = "death"
        self.draft.timeline[0].event_type = "death"
        self.check("timeline: Expected exactly one death event.")
        self.draft.timeline[0].event_type = "unknown"
        self.check("timeline[event_001].event_type: Invalid event type.")

    def test_death_timestamp(self):
        self.draft.crime.time_of_death = "20:05"
        self.check("crime.time_of_death: Invalid timestamp format.")
        self.draft.crime.time_of_death = "1946-05-18T20:06:00"
        self.check("crime.time_of_death: Timestamp does not match the death event.")

    def test_death_requires_victim_participation(self):
        self.draft.timeline[3].participant_ids.remove("victim")
        self.check("timeline: The death event must include the victim as a participant.")

    def test_character_references(self):
        for field in ("participant_ids", "witness_ids"):
            for ids, message in [(["absent"], "Unknown character ID 'absent'."),
                                 (["victim", "victim"], "Duplicate character IDs.")]:
                with self.subTest(field=field, ids=ids):
                    self.draft = gallery_draft()
                    setattr(self.draft.timeline[0], field, ids)
                    self.check(f"timeline[event_001].{field}: {message}")

    def test_observation_limits_and_duplicates(self):
        solution = self.draft.solution
        original = solution.decisive_observations
        for items in (original[:2], original + ["The chair was overturned."]):
            solution.decisive_observations = items
            self.check("solution.decisive_observations: Expected between 3 and 6 observations.")
        solution.decisive_observations = original[:3]
        self.check()
        solution.decisive_observations.append(original[0].upper() + " ")
        self.check("solution.decisive_observations: Duplicate observations.")

    def test_innocent_exclusion_membership(self):
        solution = self.draft.solution
        first, second = solution.innocent_suspect_exclusions
        for rows in ([first], [first, second, replace(first, suspect_id=NARRATIVE.culprit_id)],
                     [first, replace(second, suspect_id="suspect_9")]):
            solution.innocent_suspect_exclusions = rows
            self.check("solution.innocent_suspect_exclusions: Must contain exactly every innocent suspect.")
        solution.innocent_suspect_exclusions = [first, second, first]
        self.check("solution.innocent_suspect_exclusions: Duplicate suspect exclusions.")

    def test_empty_reasoning_chain(self):
        self.draft.solution.reasoning_chain = []
        self.check("solution.reasoning_chain: At least one reasoning step is required.")

    def test_blank_fields(self):
        self.draft.title = ""
        self.draft.crime.actual_sequence = "   "
        self.draft.solution.reasoning_chain[0] = "\t"
        self.check("narrative.title: String cannot be empty.",
                   "narrative.crime.actual_sequence: String cannot be empty.",
                   "narrative.solution.reasoning_chain[0]: String cannot be empty.")

    def test_invalid_configuration_stops_validation(self):
        self.draft.timeline.clear()
        self.check("narrative_configuration: Expected NarrativeConfiguration.", config={})
        self.check("narrative_configuration.year: Invalid year.", config=replace(NARRATIVE, year=1950))
        self.check("narrative_configuration.culprit_id: Invalid culprit assignment.",
                   config=replace(NARRATIVE, culprit_id="suspect_4"))

    def test_direct_dataclass_types_stop_validation(self):
        self.draft.victim.age = True
        self.draft.timeline[0].participant_ids = [{}]
        self.draft.solution.innocent_suspect_exclusions[0] = None
        self.check("narrative.victim.age: Expected int, received bool.",
                   "narrative.timeline[0].participant_ids[0]: Expected str, received dict.",
                   "narrative.solution.innocent_suspect_exclusions[0]: Expected SuspectExclusionDraft.")


class SuspectConfigurationTests(TestCase):
    def test_seed_and_order(self):
        for count in (3, 4, 5):
            portraits = ARTWORK.suspect_image_ids + ("female_young_01", "male_middle_01")
            artwork = replace(ARTWORK, suspect_image_ids=portraits[:count])
            rows = generate_suspect_configurations(artwork, Random(42))
            self.assertEqual(rows, generate_suspect_configurations(artwork, Random(42)))
            self.assertEqual([row.id for row in rows], [f"suspect_{n}" for n in range(1, count + 1)])
            self.assertEqual(tuple(row.image_id for row in rows), artwork.suspect_image_ids)

    def test_demographics_and_age_ranges(self):
        expected = [("female", "middle", 35, 59), ("male", "young", 18, 34), ("male", "old", 60, 80)]
        ages = set()
        for seed in range(64):
            rows = generate_suspect_configurations(ARTWORK, Random(seed))
            for row, (gender, group, low, high) in zip(rows, expected, strict=True):
                self.assertEqual((row.gender, row.age_group), (gender, group))
                self.assertIs(type(row.age), int)
                self.assertTrue(low <= row.age <= high)
            ages.add(rows[-1].age)
        self.assertGreater(len(ages), 1)

    def test_invalid_portrait_selections(self):
        portraits = ARTWORK.suspect_image_ids
        for selection, diagnostic in [
            (portraits[:2], "Expected between 3 and 5 portraits."),
            (portraits + portraits, "Expected between 3 and 5 portraits."),
            (portraits[:2] + portraits[:1], "Duplicate suspect portraits are not allowed."),
            (portraits[:2] + ("absent",), "Unknown portrait ID: absent"),
            (portraits[:2] + ([],), "Every portrait ID must be a string."),
            (list(portraits), "Portrait IDs must be a tuple."),
        ]:
            with self.subTest(selection=selection):
                artwork = replace(ARTWORK, suspect_image_ids=selection)
                with self.assertRaises(SuspectConfigurationError) as caught:
                    generate_suspect_configurations(artwork, Random(1))
                self.assertEqual(str(caught.exception), diagnostic)

    def test_invalid_artwork_object(self):
        for value in (None, {}, ARTWORK.suspect_image_ids):
            with self.subTest(value=value), self.assertRaisesRegex(SuspectConfigurationError, "Invalid artwork configuration"):
                generate_suspect_configurations(value)
