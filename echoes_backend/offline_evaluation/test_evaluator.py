import json
import sys
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from django.test import SimpleTestCase

from detective.views import validate_case
from .evaluator import blind_input, evaluate, main


FIXTURES = Path(__file__).with_name("fixtures")


def load(name):
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


class OfflineEvaluationTests(SimpleTestCase):
    def setUp(self):
        self.data = load("solvable")

    def assert_error(self, code, path):
        report = evaluate(self.data)
        self.assertEqual(report["structural_status"], "fail")
        errors = [(f["code"], f["path"]) for f in report["findings"] if f["severity"] == "error"]
        self.assertIn((code, path), errors)

    def test_valid_and_semantic_controls_also_pass_production_validation(self):
        for name in ("solvable", "timeline", "hidden_fact", "ambiguous", "unsupported_forensics"):
            with self.subTest(name=name):
                data = load(name)
                validate_case(data)
                self.assertEqual(evaluate(data), {"structural_status": "pass", "findings": []})

    def test_invalid_fixture_collects_all_errors(self):
        self.data = load("invalid")
        with self.assertRaises(ValueError):
            validate_case(self.data)
        self.assertEqual(len(evaluate(self.data)["findings"]), 5)
        self.assert_error("missing", "$.victim.profile")
        self.assert_error("count", "$.clues")
        self.assert_error("reference", "$.solution.culprit_id")
        self.assert_error("reference", "$.solution.evidence_ids[4]")
        self.assert_error("duplicate", "$.suspects[1].id")

    def test_invalid_types_and_blank_fields(self):
        for data in (None, [], 3, "case"):
            self.assertEqual(evaluate(data)["structural_status"], "fail")
        self.data.update(title="  ", suspects={}, victim=[], solution=None)
        self.data["clues"][0]["observation"] = {}
        self.assert_error("text", "$.title")
        self.assert_error("type", "$.suspects")
        self.assert_error("type", "$.victim")
        self.assert_error("type", "$.solution")
        self.assert_error("text", "$.clues[0].observation")

    def test_counts(self):
        for size in (2, 6):
            self.data["suspects"] = (load("solvable")["suspects"] * 2)[:size]
            self.assert_error("count", "$.suspects")
        self.data["clues"].append(self.data["clues"][0])
        self.assert_error("count", "$.clues")

    def test_invalid_and_repeated_references(self):
        self.data["solution"].update(culprit_id="absent", evidence_ids=["clue_1", "clue_1", {}])
        self.assert_error("reference", "$.solution.culprit_id")
        self.assert_error("duplicate", "$.solution.evidence_ids[1]")
        self.assert_error("reference", "$.solution.evidence_ids[2]")
        self.data["solution"]["evidence_ids"] = []
        self.assert_error("type", "$.solution.evidence_ids")

    def test_duplicate_ids_and_portraits(self):
        for group in ("suspects", "clues"):
            rows = self.data[group]
            rows[1]["id"] = rows[0]["id"]
            self.assert_error("duplicate", f"$.{group}[1].id")
        self.data["suspects"][1]["image_id"] = self.data["suspects"][0]["image_id"]
        self.assert_error("duplicate", "$.suspects[1].image_id")

    def test_disallowed_images(self):
        self.data["victim"]["image_id"] = "missing"
        self.assert_error("image", "$.victim.image_id")
        for group in ("suspects", "clues"):
            self.data[group][0]["image_id"] = "missing"
            self.assert_error("image", f"$.{group}[0].image_id")

    def test_word_boundaries(self):
        for obj, key, prefix, limit in (
            (self.data, "title", "$", 8),
            (self.data, "introduction", "$", 70),
            (self.data, "crime_scene_description", "$", 70),
            (self.data["victim"], "profile", "$.victim", 45),
            (self.data["suspects"][0], "profile", "$.suspects[0]", 45),
            (self.data["suspects"][0], "alibi", "$.suspects[0]", 35),
            (self.data["clues"][0], "name", "$.clues[0]", 6),
            (self.data["clues"][0], "location", "$.clues[0]", 10),
            (self.data["clues"][0], "description", "$.clues[0]", 25),
            (self.data["clues"][0], "observation", "$.clues[0]", 25),
            (self.data["clues"][0], "relevance", "$.clues[0]", 25),
            (self.data["solution"], "explanation", "$.solution", 250),
        ):
            with self.subTest(key=key, prefix=prefix), patch.dict(obj, {key: "word " * limit}):
                self.assertEqual(evaluate(self.data)["structural_status"], "pass")
                obj[key] += "extra"
                self.assert_error("words", f"{prefix}.{key}")

    def test_repeated_image_is_independent_of_clue_id_and_prose(self):
        clues = self.data["clues"]
        clues[1]["image_id"] = clues[0]["image_id"]
        self.assert_error("duplicate", "$.clues[1].image_id")
        self.assertEqual(len(evaluate(self.data)["findings"]), 1)
        with self.assertRaisesRegex(ValueError, "Evidence image must be unique"):
            validate_case(self.data)

    def test_distinct_variants_pass_and_bad_suffixes_fail(self):
        for i, clue in enumerate(self.data["clues"], 1):
            clue["image_id"] = f"letter_{i:02}"
        validate_case(self.data)
        self.assertEqual(evaluate(self.data)["structural_status"], "pass")
        for value in ("letter", "letter_00", "letter_06", "letter_1", "photograph"):
            with self.subTest(value=value):
                self.data["clues"][0]["image_id"] = value
                self.assert_error("image", "$.clues[0].image_id")
                with self.assertRaisesRegex(ValueError, "Invalid evidence image ID"):
                    validate_case(self.data)

    def test_hidden_fact_only_changes_private_solution(self):
        ambiguous = load("ambiguous")
        hidden = load("hidden_fact")
        self.assertEqual(blind_input(ambiguous), blind_input(hidden))
        self.assertNotIn("conductor", json.dumps(blind_input(hidden)))
        self.assertIn("conductor", hidden["solution"]["explanation"])
        self.assertNotIn("conductor", ambiguous["solution"]["explanation"])

    def test_duplicate_evidence_ignores_identifiers(self):
        clues = self.data["clues"]
        clues[1] = dict(clues[0], id="clue_2", image_id="letter_05")
        self.assert_error("duplicate_content", "$.clues[1]")

    def test_modern_language_only_warns(self):
        self.data["introduction"] = "A mobile phone with GPS."
        self.data["solution"]["explanation"] = "DNA profiling."
        report = evaluate(self.data)
        self.assertEqual(report["structural_status"], "pass")
        self.assertEqual(len(report["findings"]), 2)
        for finding in report["findings"]:
            self.assertEqual((finding["severity"], finding["code"]), ("warning", "modern_term"))

    def test_blind_projection_ignores_extras_and_solution(self):
        expected = deepcopy(self.data)
        del expected["solution"]
        self.data["solution"] = {"explanation": "PRIVATE"}
        self.data["notes"] = "PRIVATE"
        self.data["victim"]["solution"] = self.data["solution"]
        self.data["suspects"][0]["culprit_id"] = "PRIVATE"
        self.data["clues"][0]["explanation"] = "PRIVATE"
        for path in ("$.notes", "$.victim.solution", "$.suspects[0].culprit_id", "$.clues[0].explanation"):
            self.assert_error("unexpected", path)
        original = deepcopy(self.data)
        result = blind_input(self.data)
        self.assertEqual(result, expected)
        result["clues"][0].clear()
        self.assertEqual(self.data, original)

    def test_blind_rejects_nested_payload_in_approved_field(self):
        self.data["victim"]["name"] = self.data["solution"]
        with self.assertRaises(ValueError):
            blind_input(self.data)

    def run_cli(self, *args):
        output = StringIO()
        with patch.object(sys, "argv", ["evaluator", *map(str, args)]), redirect_stdout(output):
            status = main()
        return status, json.loads(output.getvalue())

    def test_blind_cli_only_emits_public_case(self):
        status, output = self.run_cli("--blind", FIXTURES / "solvable.json")
        self.assertEqual(status, 0)
        del self.data["solution"]
        self.assertEqual(output, self.data)

    def test_batch_continues_after_bad_json(self):
        status, reports = self.run_cli(__file__, FIXTURES / "solvable.json")
        self.assertEqual(status, 1)
        self.assertEqual(reports[0]["findings"][0]["code"], "input")
        self.assertEqual(reports[1]["structural_status"], "pass")

    @patch("socket.socket.connect", side_effect=AssertionError("Network access"))
    @patch("detective.views.create_llm")
    @patch("detective.ai_provider.ChatGoogleGenerativeAI")
    @patch("detective.ai_provider.ChatGroq")
    @patch("langchain_groq.ChatGroq")
    @patch("langchain_google_genai.ChatGoogleGenerativeAI")
    def test_no_network_or_provider(self, google, groq, groq_client, google_client, factory, connect):
        for args in ([], ["--blind"]):
            status, _ = self.run_cli(*args, FIXTURES / "solvable.json")
            self.assertEqual(status, 0)
        for dependency in (google, groq, groq_client, google_client, factory, connect):
            dependency.assert_not_called()
