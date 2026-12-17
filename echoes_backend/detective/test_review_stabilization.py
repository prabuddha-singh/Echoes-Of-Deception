"""Synthetic reviewer variants and privacy cases. No live response is assumed."""
from copy import deepcopy
import json
import os
from unittest.mock import patch

from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from .generation.case_validation import CaseError, strict_json, validate_complete
from .generation.pipeline import normalize_review_path, repair, review, review_question_ids
from .models import Case
from .mystery_fixture import approval, complete, configuration, response
from .test_mystery_pipeline import rejection
from .test_rate_limit import failure
from .tests import create_test_case_data


def compact_pass(size=3):
    choices = {f"suspect_{i}": [2, 1, 3] for i in range(1, size + 1)}
    return dict(approval(size), question_ids=choices, support="clue_1 corroborates s1r1q2.")


class ReviewNormalizationTests(SimpleTestCase):
    def setUp(self):
        self.case = complete(create_test_case_data())

    def test_path_forms_and_idempotence(self):
        for alias, canonical in (
            ("suspects[0].profile", "suspects.0.profile"),
            ("suspects.suspect_1.profile", "suspects.0.profile"),
            ("suspects[1].alibi", "suspects.1.alibi"),
            ("clues[0].observation", "clues.0.observation"),
            ("clues.clue_1.observation", "clues.0.observation"),
            ("solution.people.suspect_1.rounds[0][0].answer",
             "solution.people.suspect_1.rounds.0.0.answer"),
        ):
            with self.subTest(alias=alias):
                self.assertEqual(normalize_review_path(self.case, alias), canonical)
                self.assertEqual(normalize_review_path(self.case, canonical), canonical)

    def test_identifiers_follow_records_not_suffixes(self):
        for group, key in (("suspects", "suspect_1"), ("clues", "clue_1")):
            records = self.case[group]
            records.reverse()
            self.assertEqual(normalize_review_path(self.case, f"{group}.{key}.name"),
                             f"{group}.{len(records)-1}.name")
            records[0]["id"] = key
            with self.assertRaisesRegex(CaseError, "ambiguous entity"):
                review(self.case, rejection(f"{group}.{key}.name"))

    def test_invalid_paths_are_rejected_without_echoing_values(self):
        for path in ("suspects.suspect_8.profile", "clues.clue_9.location", "suspects[-1].profile",
                     "suspects[3].profile", "clues.5.observation", "suspects[01].profile",
                     "clues.[0].location", "clues[0]location", "suspects..profile",
                     "solution.people.suspect_1.rounds[0][3].answer", "solution.__class__",
                     "suspects.0.name.upper", "clues.private-marker.location", "clues[0].location "):
            with self.subTest(path=path), self.assertRaises(CaseError) as raised:
                review(self.case, rejection(path))
            self.assertIn("review.issues.0.path", raised.exception.diagnostic)
            self.assertNotIn("private-marker", raised.exception.diagnostic)

    def test_aliases_keep_all_findings_without_mutation(self):
        result = rejection("suspects.suspect_1.alibi")
        result["issues"].append(dict(result["issues"][0], path="suspects[0].alibi", reason="Second"))
        result["issues"].extend(rejection("clues[2].location")["issues"])
        before = deepcopy((self.case, result))
        issues = review(self.case, result)
        self.assertEqual(list(issues), ["suspects.0.alibi", "clues.2.location"])
        self.assertEqual([pair[0] for pair in issues["suspects.0.alibi"]], ["private-review-marker", "Second"])
        self.assertEqual((self.case, result), before)

    def test_alias_does_not_grant_permission_to_change_identity(self):
        issues = review(self.case, rejection("suspects.suspect_1.id"))
        with self.assertRaisesRegex(CaseError, "protected field"):
            repair(self.case, issues, {"suspects.0.id": "suspect_9"})

    def test_both_selection_formats_for_all_roster_sizes(self):
        for size in (3, 4, 5):
            with self.subTest(size=size):
                case = complete(create_test_case_data(), size)
                result = compact_pass(size)
                before = deepcopy((case, result))
                self.assertEqual(review(case, result), {})
                self.assertEqual(review(case, approval(size)), {})
                self.assertEqual((case, result), before)

    def test_choices_resolve_to_bank_ids(self):
        people = self.case["solution"]["people"]
        people["suspect_1"]["rounds"][0][1]["id"] = "bank-marker"
        selections = compact_pass()["question_ids"]
        ids = review_question_ids(people, selections, True)
        self.assertEqual(ids[:3], ["bank-marker", "s1r2q1", "s1r3q3"])

    def test_missing_unknown_and_duplicate_suspects(self):
        choices = compact_pass()["question_ids"]
        for value in ({}, {"suspect_1": [1, 2, 3]}, dict(choices, suspect_4=[2, 1, 3])):
            with self.subTest(value=value), self.assertRaises(CaseError):
                review(self.case, dict(compact_pass(), question_ids=value))
        raw = json.dumps(compact_pass()).replace('"suspect_1":', '"suspect_1":[1,1,1],"suspect_1":')
        with self.assertRaisesRegex(CaseError, "duplicate key"):
            strict_json(raw)

    def test_invalid_round_counts_types_and_bounds(self):
        for choices in (None, {}, "213", [], [2, 1], [2, 1, 3, 2], [2, True, 3], [2, False, 3],
                        [2, 1.0, 3], [2, "1", 3], [2, 0, 3], [2, 4, 3], [2, -1, 3]):
            result = compact_pass()
            result["question_ids"]["suspect_2"] = choices
            with self.subTest(choices=choices), self.assertRaises(CaseError):
                review(self.case, result)

    def test_compact_pass_keeps_citation_and_evidence_requirements(self):
        for change in (dict(support=""), dict(support="No path"), dict(support="clue_1 s1r1q1"),
                       dict(support="clue_1 s9r1q2"), dict(support="clue_9 s1r1q2"),
                       dict(evidence_ids=["clue_1"]), dict(evidence_ids=["clue_1","clue_2","clue_9"])):
            with self.subTest(change=change), self.assertRaises(CaseError):
                review(self.case, dict(compact_pass(), **change))

    def test_fail_can_report_no_path_but_contradictions_are_rejected(self):
        for empty in ([], {}):
            self.assertTrue(review(self.case, dict(rejection(), question_ids=empty)))
        for result in (dict(rejection(), issues=[]), dict(compact_pass(), issues=rejection()["issues"]),
                       dict(rejection(), question_ids={"suspect_1": [1, 1, 1]})):
            with self.assertRaises(CaseError):
                review(self.case, result)


class StabilizationEndpointTests(TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, AI_MAX_TOTAL_WAIT_SECONDS="120",
                                    AI_MAX_RETRY_WAIT_SECONDS="65", AI_REQUEST_TIMEOUT_SECONDS="420"))
        self.enterContext(patch("detective.views.get_provider_name", return_value="groq"))
        self.enterContext(patch("detective.generation.pipeline.configure", return_value=configuration()))
        self.invoke = self.enterContext(patch("detective.views.create_llm")).return_value.invoke
        self.sleep = self.enterContext(patch("detective.generation.pipeline.sleep"))
        self.case = complete(create_test_case_data())
        self.person = self.case["solution"]["people"]["suspect_1"]
        self.item = self.person["rounds"][0][0]
        self.suspect = self.case["suspects"][0]
        self.claim = "I waited in the reading room."
        self.suspect["alibi"] = self.claim
        self.patch = {"suspects.0.alibi": "Claims to have waited in the reading room."}

    def run_case(self, replies, status):
        self.invoke.reset_mock()
        self.invoke.side_effect = [response(item) if isinstance(item, dict) else item for item in replies]
        with self.assertLogs("detective.views", level="INFO") as logs:
            result = self.client.post(reverse("generate_case"))
        self.assertEqual(result.status_code, status)
        self.assertEqual(self.invoke.call_count, len(replies))
        self.assertEqual(Case.objects.count(), int(status == 201))
        for marker in ("hidden ruby", "private-provider-payload", "private-review-marker", "Private reconstruction"):
            self.assertNotIn(marker, str(logs.output) + result.content.decode())
        return logs.records[-1].args

    def test_own_repetition_requires_rewording_then_mandatory_review(self):
        self.item["answer"] = self.claim
        with self.assertRaisesRegex(CaseError, "contains private text"):
            validate_complete(self.case, configuration())
        metrics = self.run_case([self.case, self.patch, compact_pass()], 201)
        self.assertEqual(metrics["calls"], 3)
        self.assertEqual(metrics["reverification"]["verdict"], "PASS")
        saved = Case.objects.get()
        self.assertEqual(saved.public_data["suspects"][0]["alibi"], self.patch["suspects.0.alibi"])
        self.assertEqual(saved.solution, self.case["solution"])

    def test_public_claim_with_additional_private_discovery(self):
        self.item["answer"] = self.claim + " I saw the hidden ruby."
        self.run_case([self.case, compact_pass()], 201)
        self.assertEqual(Case.objects.get().public_data["suspects"][0]["alibi"], self.claim)

    def test_embedding_complete_distinctive_reply_still_blocks_after_patch(self):
        self.item["answer"] = "I saw the hidden ruby."
        self.suspect["alibi"] = "He said I saw the hidden ruby."
        self.run_case([self.case, {"suspects.0.alibi": "She said I saw the hidden ruby."}], 502)

    def test_other_suspect_answer_and_solution_leaks_are_fatal(self):
        solution = self.case["solution"]
        solution["people"]["suspect_2"]["rounds"][0][1]["answer"] = "I discovered the hidden ruby."
        for value in ("I discovered the hidden ruby.", solution["explanation"], solution["actual_sequence"],
                      solution["culprit_id"], self.person["concealed_information"], self.person["explanation"]):
            with self.subTest(value=value):
                self.suspect["alibi"] = "Witness wrote: " + value
                self.run_case([self.case], 502)

    def test_own_overlap_cannot_hide_another_leak(self):
        self.item["answer"] = self.claim
        self.suspect["alibi"] = self.claim + " " + self.person["concealed_information"]
        self.run_case([self.case], 502)

    def test_alibi_correction_cannot_bypass_rejection_or_allow_second_patch(self):
        self.item["answer"] = self.claim
        self.run_case([self.case, self.patch, rejection("clues[0].location")], 502)

    def test_normalized_blocker_reaches_canonical_patch_and_reverification(self):
        report = rejection("solution.people.suspect_1.rounds[0][0].answer")
        path = "solution.people.suspect_1.rounds.0.0.answer"
        metrics = self.run_case([self.case, report, {path: "I arrived at dusk."}, compact_pass()], 201)
        self.assertEqual(metrics["verification"]["blockers"], [path])
        self.assertEqual(metrics["calls"], 4)
        self.assertEqual(metrics["reverification"]["verdict"], "PASS")

    def test_protected_alias_and_invalid_pass_do_not_persist(self):
        self.run_case([self.case, rejection("clues.clue_1.id")], 502)
        self.run_case([self.case, dict(compact_pass(), question_ids={})], 502)

    def test_retry_reuses_review_and_timeout_then_accepts_compact_path(self):
        metrics = self.run_case([self.case, failure("3"), compact_pass()], 201)
        self.sleep.assert_called_once_with(3)
        self.assertEqual(self.invoke.call_args_list[1], self.invoke.call_args_list[2])
        self.assertEqual(self.invoke.call_args.kwargs["timeout"], 180)
        self.assertEqual((metrics["calls"], metrics["provider_attempts"]), (2, 3))
        self.assertEqual(Case.objects.get().solution, self.case["solution"])

    def test_exhausted_retry_and_timeout_fail_without_persistence(self):
        self.run_case([self.case, failure("3"), failure("3")], 502)
        self.sleep.assert_called_once_with(3)
        self.run_case([self.case, TimeoutError("private-provider-payload")], 502)
        self.sleep.assert_called_once_with(3)
