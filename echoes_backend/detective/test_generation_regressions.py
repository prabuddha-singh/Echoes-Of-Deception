import json
import os
import runpy
from copy import deepcopy
from unittest.mock import patch

from django.db import OperationalError
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from .caseConstraints import GEMINI_MODEL
from .generation.case_validation import CaseError, validate_case
from .imageCatalogue import EVIDENCE_IMAGE_CATALOGUE, SUSPECT_IMAGE_CATALOGUE
from .models import Case
from .tests import create_test_case_data
from .mystery_fixture import approval, complete, configuration, response as provider_response


PRIVATE = "PRIVATE-EXPLANATION-9284"
INVALID_JSON = "AI returned invalid JSON. Try again."
INVALID_CASE = "Generated case failed validation. Try again."
PROVIDER_ERROR = "AI invocation failed. Check the Django terminal."


class GenerationRegressionTests(TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, clear=True, AI_PROVIDER="gemini",
                                     GOOGLE_API_KEY="mock-key"))
        self.provider = self.enterContext(patch("detective.ai_provider.ChatGoogleGenerativeAI"))
        self.invoke = self.provider.return_value.invoke
        self.invoke.return_value.response_metadata = {"finish_reason": "STOP"}
        self.invoke.return_value.usage_metadata = {"total_tokens": 120}

        self.config = configuration()
        self.enterContext(patch("detective.generation.pipeline.configure", return_value=self.config))
        self.case = complete(create_test_case_data())
        self.case["solution"]["explanation"] = PRIVATE
        self.expected = deepcopy(self.case)
        self.solution = self.expected.pop("solution")
        self.public = {key: self.expected[key] for key in ("victim", "suspects", "clues")}

    def generate(self, content=None):
        self.invoke.return_value.content = json.dumps(self.case) if content is None else content
        if not isinstance(self.invoke.side_effect, Exception):
            self.invoke.side_effect = [self.invoke.return_value, provider_response(approval())]
        with self.assertLogs("detective.views", level="DEBUG") as logs:
            response = self.client.post(reverse("generate_case"))
        self.log_output = logs.output
        for marker in (PRIVATE, "mock-key"):
            self.assertNotIn(marker, "\n".join(logs.output))
            self.assertNotIn(marker, response.content.decode())
        return response

    def assert_failure(self, status, message, content=None):
        response = self.generate(content)
        self.assertEqual(response.status_code, status)
        self.assertEqual(response.json(), {"error": message})
        self.assertFalse(Case.objects.exists())

    def assert_success(self, content=None):
        response = self.generate(content)
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(self.invoke.call_count, 2)
        self.assertIn("Critically review", self.invoke.call_args.args[0])
        self.assertEqual(self.provider.call_args.kwargs["model"], GEMINI_MODEL)
        saved = Case.objects.get()
        self.assertEqual(saved.public_data, self.public)
        self.assertEqual(saved.solution, self.solution)
        expected = {"id": str(saved.pk), **self.expected}
        self.assertEqual(response.json(), expected)
        self.assert_retrieved(saved, expected)

    def assert_retrieved(self, saved, expected):
        response = self.client.get(reverse("get_case", args=[saved.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), expected)

    def test_duplicate_evidence_image_not_saved(self):
        self.case["clues"][1]["image_id"] = self.case["clues"][0]["image_id"]
        with self.assertRaisesRegex(CaseError, r"^Evidence image must be unique\.$"):
            validate_case(self.case)
        # The scripted second response is a review, not a valid artwork patch.
        self.assert_failure(502, INVALID_CASE)
        self.assertEqual(self.invoke.call_count, 2)
        correction = self.invoke.call_args.args[0]
        self.assertEqual(set(json.loads(correction.split("\nIssues:\n")[1])),
                         {"clues.1.image_id", "clues.1.description"})

    def test_generation_prompt_artwork_and_mystery_contract(self):
        self.assert_success()
        prompt = self.invoke.call_args_list[0].args[0]
        lines = set(prompt.splitlines())
        allowed = prompt.split("Allowed evidence image IDs:\n")[1].splitlines()[0]
        self.assertEqual(json.loads(allowed), list(self.config.art.evidence_image_ids))
        for key, entry in EVIDENCE_IMAGE_CATALOGUE.items():
            self.assertEqual(f"{key}: {entry['description']} Environment: {entry['environment']}" in lines,
                             key in self.config.art.evidence_image_ids)
        for key, entry in SUSPECT_IMAGE_CATALOGUE.items():
            self.assertEqual(f"{key}: Age group: {entry['age_group']}. {entry['description']}" in lines,
                             key in self.config.art.suspect_image_ids)
        example, _ = json.JSONDecoder().raw_decode(
            prompt.split("Use exactly the following JSON structure:", 1)[1].lstrip()
        )
        self.assertEqual(set(example), set(self.case))
        self.assertEqual(example["victim"]["image_id"], "VictimImage")
        for group in ("victim", "solution"):
            self.assertEqual(set(example[group]), set(self.case[group]))
        for group in ("suspects", "clues"):
            self.assertEqual(set(example[group][0]), set(self.case[group][0]))
        normalized = " ".join(prompt.split())
        for requirement in (
            "Generate exactly one victim.",
            "Generate between 3 and 5 suspects.",
            "Generate exactly 5 evidence items.",
            "Timeline of 3-12 confirmed events",
            "Every suspect must have a unique portrait identifier.",
            "Every evidence item uses a distinct image identifier.",
            "Evidence descriptions must match the selected artwork's visible physical characteristics",
            "Evidence locations must be compatible with the environments shown in the selected illustrations.",
            "Decisive deductions must combine independent pieces of corroborating information.",
            "The complete public case must support exactly one defensible solution",
            "facts required to exclude alternative culprits must appear explicitly within the public fields.",
            "No public field directly reveals the final solution.",
        ):
            self.assertIn(requirement, normalized)

    def test_historical_image_ids_round_trip_without_rewriting(self):
        self.public["victim"]["image_id"] = "victim_female"
        self.public["suspects"][0]["image_id"] = "female_01"
        self.public["clues"][0]["image_id"] = "photograph"
        saved = Case.objects.create(
            **{k: self.case[k] for k in ("title", "introduction", "crime_scene_description")},
            public_data=self.public, solution=self.solution,
        )
        self.assert_retrieved(saved, {"id": str(saved.pk), **self.expected})
        saved.refresh_from_db()
        self.assertEqual(saved.public_data, self.public)
        self.assertEqual(saved.solution, self.solution)

    def test_victim_private_fields_filtered_before_storage_and_on_both_endpoints(self):
        self.case["victim"]["solution"] = self.solution
        self.case["victim"]["notes"] = PRIVATE
        self.assert_success()

    def test_suspect_private_fields_filtered_before_storage_and_on_both_endpoints(self):
        self.case["suspects"][-1].update(culprit_id=PRIVATE, is_culprit=True)
        self.assert_success()

    def test_clue_private_fields_filtered_before_storage_and_on_both_endpoints(self):
        self.case["clues"][-1].update(explanation=PRIVATE, evidence_ids=["clue_1"])
        self.assert_success()

    def test_nested_values_in_required_text_rejected_before_storage(self):
        for obj, field in (
            (self.case["victim"], "profile"),
            (self.case["suspects"][1], "alibi"),
            (self.case["clues"][2], "observation"),
        ):
            for value in (self.solution, [PRIVATE]):
                with self.subTest(field=field, kind=type(value).__name__):
                    with patch.dict(obj, {field: value}):
                        self.assert_failure(502, INVALID_CASE)

    def test_legacy_read_filters_extras_and_nested_values_without_rewriting_row(self):
        dirty = deepcopy(self.public)
        dirty["solution"] = self.solution
        dirty["victim"].update(notes=PRIVATE, profile=self.solution)
        dirty["suspects"][0].update(culprit_id=PRIVATE, alibi=[PRIVATE])
        dirty["clues"][0].update(explanation=PRIVATE, relevance=self.solution)
        saved = Case.objects.create(
            title=self.case["title"],
            introduction=self.case["introduction"],
            crime_scene_description=self.case["crime_scene_description"],
            public_data=dirty,
            solution=self.solution,
        )
        del self.expected["victim"]["profile"]
        del self.expected["suspects"][0]["alibi"]
        del self.expected["clues"][0]["relevance"]
        self.assert_retrieved(saved, {"id": str(saved.pk), **self.expected})
        saved.refresh_from_db()
        self.assertEqual(saved.public_data, dirty)
        self.assertEqual(saved.solution, self.solution)

    def test_success_logs_exclude_stored_solution(self):
        self.assert_success()

    def test_malformed_json_logs_exclude_solution_near_error(self):
        self.assert_failure(502, INVALID_JSON, json.dumps(self.case) + "!")

    def test_missing_api_key(self):
        del os.environ["GOOGLE_API_KEY"]
        self.assert_failure(500, "AI provider is not configured correctly.")
        self.assertEqual(self.log_output, [
            "ERROR:detective.views:AI provider configuration is invalid."
        ])
        self.provider.assert_not_called()

    def test_provider_failure(self):
        self.invoke.side_effect = ValueError(PRIVATE)
        self.assert_failure(502, PROVIDER_ERROR)

    def test_provider_timeout(self):
        self.invoke.side_effect = TimeoutError(PRIVATE)
        self.assert_failure(502, PROVIDER_ERROR)

    def test_empty_response(self):
        self.assert_failure(502, "AI returned no usable text.", "  \n ")

    def test_truncated_response(self):
        self.invoke.return_value.response_metadata = {"finish_reason": "MAX_TOKENS"}
        self.assert_failure(502, INVALID_JSON, json.dumps(self.case)[:-1])

    def test_markdown_fences(self):
        self.assert_success("```json\n" + json.dumps(self.case) + "\n```")

    def test_complete_json_after_opening_fence_only(self):
        # The original parser accepted a complete object without the closing fence.
        self.assert_success("```json\n" + json.dumps(self.case))

    def test_text_blocks_between_fields(self):
        first, rest = json.dumps(self.case).split(",", 1)
        self.assert_success([
            {"type": "text", "text": first + ","},
            {"type": "metadata", "text": "ignored"},
            {"type": "text", "text": rest},
        ])

    def test_text_blocks_split_inside_title(self):
        content = json.dumps(self.case)
        split = content.index(self.case["title"]) + 2
        self.assert_success([
            {"type": "text", "text": content[:split]},
            {"type": "text", "text": content[split:]},
        ])

    def test_invalid_structure(self):
        self.case["clues"].pop()
        self.assert_failure(502, INVALID_CASE)

    def test_database_failure(self):
        with patch.object(Case.objects, "create", side_effect=OperationalError(PRIVATE)) as create:
            self.assert_failure(500, "Unable to save the generated case.")
        create.assert_called_once()


class ConnectionCheckTests(SimpleTestCase):
    @patch.dict(os.environ, clear=True, GOOGLE_API_KEY="mock-key")
    @patch("langchain_google_genai.ChatGoogleGenerativeAI")
    def test_import_does_not_construct_or_invoke_provider(self, provider):
        # Execute the module body even if another test has already imported it.
        runpy.run_module("detective.gemini_connection_check", run_name="detective.connection_import")
        provider.assert_not_called()
        provider.return_value.invoke.assert_not_called()
