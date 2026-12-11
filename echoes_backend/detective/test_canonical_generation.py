"""Offline canonical generation contracts."""
import json
from collections import Counter
from random import Random
from unittest import TestCase

from .canonical_test_fixture import mystery_fixture
from .generation import canonical, diversity
from .generation.artwork import generate_artwork_configuration
from .generation.text_constraints import SUSPECT_TEXT_CONSTRAINTS, validate_text
from .imageCatalogue import EVIDENCE_IMAGE_CATALOGUE, SUSPECT_IMAGE_CATALOGUE


class SerializationTests(TestCase):
    def test_round_trips_preserve_every_value_and_nested_type(self):
        mystery = mystery_fixture()
        payload = mystery.to_dict()
        serialized = mystery.to_json()
        self.assertEqual(json.loads(serialized), payload)
        self.assertIn("André", serialized)
        for rebuilt in (canonical.CanonicalMystery.from_dict(payload),
                        canonical.CanonicalMystery.from_json(serialized)):
            self.assertEqual(rebuilt, mystery)
            self.assertEqual(rebuilt.to_dict(), payload)
            self.assertIsInstance(rebuilt.public_fact_disclosure, canonical.PublicFactDisclosure)
            for disclosure in rebuilt.public_fact_disclosure.suspect_disclosures.values():
                self.assertIsInstance(disclosure, canonical.SuspectFactDisclosure)
            for field, kind in (("crime", canonical.Crime), ("victim", canonical.Victim),
                                ("solution_requirements", canonical.SolutionRequirements)):
                self.assertIsInstance(getattr(rebuilt, field), kind)
            for field, kind in (("suspects", canonical.Suspect), ("timeline", canonical.TimelineEvent),
                                ("facts", canonical.CanonicalFact), ("red_herrings", canonical.RedHerring),
                                ("evidence", canonical.Evidence)):
                for item in getattr(rebuilt, field):
                    self.assertIsInstance(item, kind)
        payload["suspects"][0]["knowledge_fact_ids"].clear()
        self.assertTrue(mystery.suspects[0].knowledge_fact_ids)

    def test_required_and_unexpected_fields(self):
        for key in mystery_fixture().to_dict():
            payload = mystery_fixture().to_dict()
            del payload[key]
            with self.subTest(key=key):
                self.assert_parse_error(payload, f"mystery: Missing required fields ['{key}'].")
        for key, path, location in [
            ("death_event_id", "mystery.crime", lambda p: p["crime"]),
            ("event_type", "mystery.timeline[0]", lambda p: p["timeline"][0]),
            ("alibi_fact_ids", "mystery.public_fact_disclosure.suspect_disclosures['suspect_1']",
             lambda p: p["public_fact_disclosure"]["suspect_disclosures"]["suspect_1"]),
        ]:
            payload = mystery_fixture().to_dict()
            del location(payload)[key]
            self.assert_parse_error(payload, f"{path}: Missing required fields ['{key}'].")
        for path, location in [("mystery", lambda p: p), ("mystery.victim", lambda p: p["victim"])]:
            payload = mystery_fixture().to_dict()
            location(payload)["extra"] = 1
            self.assert_parse_error(payload, f"{path}: Unexpected fields ['extra'].")

    def assert_parse_error(self, payload, message):
        with self.assertRaises(canonical.CanonicalParseError) as caught:
            canonical.CanonicalMystery.from_dict(payload)
        self.assertEqual(str(caught.exception), message)

    def test_schema_type_diagnostics(self):
        for path, value, diagnostic in [
            (("red_herrings",), {}, "mystery.red_herrings: Expected list, received dict."),
            (("suspects", 1, "age"), "28", "mystery.suspects[1].age: Expected int, received str."),
            (("crime", "year"), True, "mystery.crime.year: Expected int, received bool."),
            (("timeline", 0), [], "mystery.timeline[0]: Expected object for TimelineEvent, received list."),
            (("public_fact_disclosure", "suspect_disclosures"), [],
             "mystery.public_fact_disclosure.suspect_disclosures: Expected dictionary, received list."),
            (("public_fact_disclosure", "suspect_disclosures"), {1: {}},
             "mystery.public_fact_disclosure.suspect_disclosures.key: Expected str, received int."),
            (("public_fact_disclosure", "suspect_disclosures", "suspect_1"), None,
             "mystery.public_fact_disclosure.suspect_disclosures['suspect_1']: Expected object for SuspectFactDisclosure, received NoneType."),
        ]:
            with self.subTest(path=path):
                payload = mystery_fixture().to_dict()
                parent = payload
                for key in path[:-1]:
                    parent = parent[key]
                parent[path[-1]] = value
                self.assert_parse_error(payload, diagnostic)

    def test_json_decoder_contract(self):
        for raw, message in [
            ("{", "Invalid JSON at line 1, column 2:"),
            ('{"x":1,"x":2}', "Duplicate JSON key 'x'."),
            ('{"crime":{"year":1946,"year":1947}}', "Duplicate JSON key 'year'."),
            *((value, f"Invalid JSON constant '{value}'.") for value in ("NaN", "Infinity", "-Infinity")),
            ("[]", "mystery: Expected object for CanonicalMystery, received list."),
            ("null", "mystery: Expected object for CanonicalMystery, received NoneType."),
            (b"{}", "Expected JSON string, received bytes."),
            (None, "Expected JSON string, received NoneType."),
        ]:
            with self.subTest(raw=raw), self.assertRaises(canonical.CanonicalParseError) as caught:
                canonical.CanonicalMystery.from_json(raw)
            self.assertIn(message, str(caught.exception))

    def test_decoder_limits_use_parse_error(self):
        import sys
        depth = sys.getrecursionlimit() + 1
        inputs = {"nesting": "[" * depth + "]" * depth}
        digit_limit = sys.get_int_max_str_digits()
        if digit_limit:
            inputs["integer"] = '{"crime":{"year":' + "1" * (digit_limit + 1) + "}}"
        for kind, raw in inputs.items():
            with self.subTest(kind=kind), self.assertRaises(canonical.CanonicalParseError):
                canonical.CanonicalMystery.from_json(raw)


class DiversityTests(TestCase):
    def test_seed_panel_and_permitted_domains(self):
        configs = [diversity.generate_narrative_configuration(Random(i)) for i in range(64)]
        self.assertEqual(configs, [diversity.generate_narrative_configuration(Random(i)) for i in range(64)])
        self.assertEqual({c.suspect_count for c in configs}, {3, 4, 5})
        for field, domain in (("year", range(1940, 1950)), ("setting", diversity.SETTINGS),
                              ("motive", diversity.MOTIVES), ("investigation_structure", diversity.INVESTIGATION_STRUCTURES)):
            observed = {getattr(c, field) for c in configs}
            self.assertLessEqual(observed, set(domain))
            self.assertGreater(len(observed), 1)
        for config in configs:
            self.assertIn(config.culprit_id, [f"suspect_{i}" for i in range(1, config.suspect_count + 1)])


class ArtworkTests(TestCase):
    def test_selection_for_each_count(self):
        categories = {key.rsplit("_", 1)[0] for key in EVIDENCE_IMAGE_CATALOGUE}
        self.assertEqual(len(categories), 14)
        for count in (3, 4, 5):
            first, second = [generate_artwork_configuration(count, Random(i)) for i in (1, 2)]
            self.assertEqual(first, generate_artwork_configuration(count, Random(1)))
            self.assertNotEqual(set(first.evidence_image_ids), set(second.evidence_image_ids))
            self.assertNotEqual(set(first.suspect_image_ids), set(second.suspect_image_ids))
            for config in (first, second):
                images = config.evidence_image_ids
                self.assertEqual(len(set(images)), 28)
                self.assertLessEqual(set(images), EVIDENCE_IMAGE_CATALOGUE.keys())
                self.assertEqual(Counter(i.rsplit("_", 1)[0] for i in images), dict.fromkeys(categories, 2))
                self.assertEqual(len(config.suspect_image_ids), count)
                self.assertEqual(len(set(config.suspect_image_ids)), count)
                self.assertLessEqual(set(config.suspect_image_ids), SUSPECT_IMAGE_CATALOGUE.keys())

    def test_invalid_counts(self):
        for count in (2, 6, False):
            with self.subTest(count=count), self.assertRaisesRegex(ValueError, "^Invalid suspect count[.]$"):
                generate_artwork_configuration(count, Random(1))


class TextConstraintTests(TestCase):
    def test_word_and_character_boundaries_by_section(self):
        limits = {"profile": (25, 35, 230), "alibi": (15, 20, 135), "additional_details": (15, 20, 135)}
        self.assertEqual(limits.keys(), SUSPECT_TEXT_CONSTRAINTS.keys())
        for section, (minimum, maximum, cap) in limits.items():
            constraint = SUSPECT_TEXT_CONSTRAINTS[section]
            base = " ".join(["a"] * minimum)
            for size in (minimum - 1, minimum, maximum, maximum + 1):
                with self.subTest(section=section, words=size):
                    self.assertEqual(validate_text(" ".join(["a"] * size), constraint), minimum <= size <= maximum)
            for length in (cap - 1, cap, cap + 1):
                with self.subTest(section=section, characters=length):
                    self.assertEqual(validate_text(base.ljust(length, "x"), constraint), length <= cap)

    def test_whitespace_and_non_strings(self):
        for section, constraint in SUSPECT_TEXT_CONSTRAINTS.items():
            with self.subTest(section=section):
                self.assertTrue(validate_text("  " + "\t\n".join(["I"] * constraint.min_words) + "  ", constraint))
                for value in ("", " \n", None, 42, [], False):
                    self.assertFalse(validate_text(value, constraint))
