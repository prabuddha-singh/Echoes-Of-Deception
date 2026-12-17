"""Offline review contract, stage options and sanitized request-size diagnostics."""
from copy import deepcopy
import json
import os
from unittest.mock import patch

from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from .ai_provider import stage_output_options
from .caseConstraints import GROQ_MODEL
from .generation.case_validation import CaseError, validate_complete
from .generation.mystery_prompt import review_prompt
from .generation.pipeline import review
from .generation.rate_limit import token_limit_details
from .imageCatalogue import EVIDENCE_IMAGE_CATALOGUE, SUSPECT_IMAGE_CATALOGUE
from .models import Case
from .mystery_fixture import approval, complete, configuration, response
from .test_mystery_pipeline import rejection
from .test_rate_limit import failure
from .tests import create_test_case_data
from .views import build_public_data


class ReviewPromptTests(SimpleTestCase):
    def setUp(self):
        self.case = complete(create_test_case_data())

    def test_selected_art_and_complete_interviews_for_every_size(self):
        for size in (3, 4, 5):
            with self.subTest(size=size):
                cfg = configuration(size)
                case = complete(create_test_case_data(), size)
                # Select outside the first five records to catch pool slicing.
                for clue, image in zip(case["clues"], reversed(cfg.art.evidence_image_ids)):
                    clue.update(image_id=image, description=EVIDENCE_IMAGE_CATALOGUE[image]["description"])
                self.assertEqual(validate_complete(case, cfg), {})
                before = deepcopy((case, cfg))
                prompt = review_prompt(case, cfg)
                self.assertEqual((case, cfg), before)
                header, raw = prompt.split("\nCase:\n")
                payload = json.loads(raw)
                art = json.loads(header.split("\nArtwork by image_id:\n")[1])
                selected = {c["image_id"] for c in case["clues"]}
                self.assertEqual(len(selected), 5)
                self.assertEqual(set(art["environments"]), selected)
                for image in set(cfg.art.evidence_image_ids) - selected:
                    self.assertNotIn(f'"{image}"', prompt)
                for clue in payload["clues"]:
                    image = clue["image_id"]
                    record = EVIDENCE_IMAGE_CATALOGUE[image]
                    self.assertEqual(clue["description"], record["description"])
                    self.assertEqual(art["environments"][image], record["environment"])
                    self.assertNotIn(record["description"], header)
                self.assertEqual(set(art["portraits"]), {p.image_id for p in cfg.people})
                for p in cfg.people:
                    portrait = SUSPECT_IMAGE_CATALOGUE[p.image_id]
                    for field in ("age_group", "description"):
                        self.assertEqual(art["portraits"][p.image_id][field], portrait[field])
                self.assertEqual(payload["solution"], case["solution"])
                for key, value in build_public_data(case).items():
                    self.assertEqual(payload[key], value)
                options = [q for person in payload["solution"]["people"].values()
                           for row in person["rounds"] for q in row]
                self.assertEqual(len(options), size * 9)
                self.assertTrue(all(q["question"] and q["answer"] and q["emotion"] for q in options))
                self.assertFalse(review(case, approval(size)))

    def test_examples_are_valid_and_instructions_require_literal_citations(self):
        header = review_prompt(self.case, configuration()).split("\nArtwork by image_id:")[0]
        passed, failed = [json.loads(line) for line in header.splitlines() if line.startswith("{")]
        self.assertEqual(review(self.case, passed), {})
        self.assertIn("suspects.0.alibi", review(self.case, failed))
        for phrase in ("Illustrative examples only", "literally in support", "all five keys",
                       "Every cited clue and question", "No markdown or commentary",
                       "Only selected answers", "Never count omitted fields"):
            self.assertIn(phrase, header)

    def test_missing_fabricated_or_unselected_citations_fail_closed(self):
        for support, reason in (
            ("s1r1q1", "missing clue citation"),
            ("clue_1", "missing question citation"),
            ("clue_99 s1r1q1", "clue citation absent"),
            ("clue_1 s9r1q1", "question citation absent"),
            ("clue_3 s1r1q1", "clue citation absent"),
            ("clue_1 s1r1q2", "question citation absent"),
        ):
            with self.subTest(support=support), self.assertRaisesRegex(CaseError, reason):
                review(self.case, dict(approval(), support=support))

    def test_incomplete_path_skipped_round_and_missing_required_evidence(self):
        ids = approval()["question_ids"]
        for changes in (dict(question_ids=ids[:-1]), dict(question_ids=ids[1:]),
                        dict(evidence_ids=["clue_1"])):
            with self.subTest(changes=changes), self.assertRaises(CaseError):
                review(self.case, dict(approval(), **changes))

    def test_multiple_blockers_are_preserved(self):
        blocked = rejection("suspects.0.profile")
        blocked["issues"].extend(rejection("clues.1.location")["issues"])
        self.assertEqual(set(review(self.case, blocked)), {"suspects.0.profile", "clues.1.location"})


class ReviewInvocationTests(TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, AI_VERIFICATION_MAX_TOKENS="1500"))
        self.enterContext(patch("detective.generation.pipeline.configure", return_value=configuration()))
        self.provider = self.enterContext(patch("detective.views.get_provider_name", return_value="groq"))
        self.invoke = self.enterContext(patch("detective.views.create_llm")).return_value.invoke
        self.sleep = self.enterContext(patch("detective.generation.pipeline.sleep"))
        self.case = complete(create_test_case_data())

    def request(self, replies, status):
        self.invoke.reset_mock()
        self.invoke.side_effect = [response(item) if isinstance(item, dict) else item for item in replies]
        before = Case.objects.count()
        with self.assertLogs("detective.views", level="INFO") as captured:
            result = self.client.post(reverse("generate_case"))
        self.assertEqual(result.status_code, status)
        self.assertEqual(self.invoke.call_count, len(replies))
        self.assertEqual(Case.objects.count(), before + (status == 201))
        if status == 502:
            self.assertEqual(set(result.json()), {"error"})
        for secret in ("private-provider-payload", "private-review-marker", "private-body",
                       "secret-header", "My recollection", "Private reconstruction", "Critically review"):
            self.assertNotIn(secret, str(captured.output) + result.content.decode())
        return captured.records[-1].args

    def test_groq_budget_is_local_to_both_reviews(self):
        os.environ["AI_VERIFICATION_MAX_TOKENS"] = "1750"
        change = {"solution.people.suspect_1.rounds.0.0.answer": "I left before dusk."}
        metrics = self.request([self.case, rejection(), change, approval()], 201)
        stages = ("generation", "verification", "correction", "reverification")
        self.assertEqual([metrics[s]["output_token_budget"] for s in stages], [12000, 1750, 12000, 1750])
        self.assertEqual([c.kwargs.get("max_tokens") for c in self.invoke.call_args_list],
                         [None, 1750, None, 1750])
        self.assertEqual(metrics["calls"], 4)
        self.assertEqual(metrics["reverification"]["verdict"], "PASS")

    def test_gemini_uses_native_override_and_preserves_timeout_and_retries(self):
        self.provider.return_value = "gemini"
        metrics = self.request([self.case, approval()], 201)
        self.assertEqual(metrics["generation"]["output_token_budget"], 8196)
        self.assertNotIn("max_output_tokens", self.invoke.call_args_list[0].kwargs)
        self.assertEqual(self.invoke.call_args.kwargs,
                         {"timeout": 180, "max_retries": 1, "max_output_tokens": 1500})

    def test_default_and_invalid_overrides(self):
        os.environ.pop("AI_VERIFICATION_MAX_TOKENS")
        self.assertEqual(stage_output_options("groq", "verification"), (1500, {"max_tokens": 1500}))
        for invalid in ("0", "-1", "unknown", "12001"):
            os.environ["AI_VERIFICATION_MAX_TOKENS"] = invalid
            self.assertEqual(stage_output_options("groq", "reverification")[0], 1500)
            self.assertEqual(stage_output_options("groq", "generation"), (12000, {}))

    def test_blocking_review_and_failed_reverification_cannot_persist(self):
        self.request([self.case, rejection("solution.culprit_id")], 502)
        self.request([self.case, rejection("suspects.0.profile"),
                      {"suspects.0.profile": "A clerk."}, rejection()], 502)

    def test_truncated_valid_json_and_missing_citations_never_pass(self):
        for reason in ("length", "MAX_TOKENS"):
            item = response(approval())
            item.response_metadata["finish_reason"] = reason
            self.request([self.case, item], 502)
        self.request([self.case, dict(approval(), support="s1r1q1 only")], 502)

    def test_413_is_terminal_and_sanitized(self):
        error = failure(status=413)
        error.body = {"error": {"message": "private-body tokens per minute (TPM): Limit 8,000, Requested 8,132."}}
        error.response.headers["Authorization"] = "secret-header"
        metrics = self.request([self.case, error], 502)
        self.sleep.assert_not_called()
        stats = metrics["verification"]
        self.assertEqual(metrics["provider"], "groq")
        self.assertEqual(metrics["provider_error"], "verification")
        self.assertEqual(stats["error_type"], "RuntimeError")
        self.assertEqual(stats["model"], GROQ_MODEL)
        self.assertEqual(stats["status_code"], 413)
        self.assertEqual(stats["prompt_characters"], len(self.invoke.call_args.args[0]))
        self.assertEqual(stats["output_token_budget"], 1500)
        self.assertEqual(stats["attempt_number"], 1)
        self.assertEqual(stats["token_limit"], 8000)
        self.assertEqual(stats["requested_tokens"], 8132)
        self.assertEqual(stats["limit_category"], "TPM")

    def test_429_then_413_preserves_recovery_and_never_retries_413(self):
        metrics = self.request([self.case, failure("38"), failure(status=413)], 502)
        self.sleep.assert_called_once_with(38)
        self.assertEqual(metrics["provider_attempts"], 3)
        self.assertEqual(metrics["rate_limit_retries"], 1)
        stats = metrics["verification"]
        self.assertEqual(stats["wait_seconds"], 38)
        self.assertEqual(stats["previous_status_code"], 429)
        self.assertEqual(stats["attempt_number"], 2)
        self.assertEqual(stats["status_code"], 413)
        for item in self.invoke.call_args_list[1:]:
            self.assertEqual(item.kwargs["max_tokens"], 1500)
        for field in ("limit_category", "token_limit", "requested_tokens"):
            self.assertIsNone(stats[field])

    def test_explicit_structured_counts_only(self):
        error = failure(status=413)
        error.body = {"token_limit": 8000, "requested_tokens": "9,001", "other": "private-body"}
        self.assertEqual(token_limit_details(error),
                         {"requested_tokens": 9001, "token_limit": 8000, "limit_category": None})

    def test_explicit_token_units_without_a_limit_category(self):
        error = failure(status=413, message="Requested 9750 tokens, limit 8000 tokens.")
        self.assertEqual(token_limit_details(error),
                         {"requested_tokens": 9750, "token_limit": 8000, "limit_category": None})

    def test_malformed_or_non_token_metadata_remains_unknown(self):
        for body in ([], {"message": {"key": "private-body"}},
                     {"token_limit": True, "requested_tokens": -1},
                     {"token_limit": "9" * 300, "requested_tokens": "12.5"},
                     {"message": "Limit 8000 bytes, Requested 10000 bytes"},
                     {"message": "TPM: Limit 8000.5, Requested 99999999999999999999"}):
            with self.subTest(body=body):
                error = failure(status=413)
                error.body = body
                stats = self.request([self.case, error], 502)["verification"]
                self.assertIsNone(stats["requested_tokens"])
                self.assertIsNone(stats["token_limit"])
