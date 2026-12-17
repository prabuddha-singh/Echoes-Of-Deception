"""Offline diagnostic coverage. Generated content must never become a log message."""
from copy import deepcopy
from unittest.mock import patch

from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from .generation.case_validation import CaseError, strict_json, validate_complete
from .generation.pipeline import review
from .models import Case
from .mystery_fixture import approval, complete, configuration, response
from .tests import create_test_case_data


SECRET = "PRIVATE-ANSWER-DO-NOT-LOG"


class DiagnosticTests(SimpleTestCase):
    def setUp(self):
        self.config = configuration()
        self.case = complete(create_test_case_data())
        self.solution = self.case["solution"]

    def diagnostic(self):
        with self.assertRaises(CaseError) as raised:
            validate_complete(self.case, self.config)
        message = raised.exception.diagnostic
        self.assertNotIn(SECRET, message)
        return message

    def test_missing_and_extra_question_fields(self):
        option = self.solution["people"]["suspect_2"]["rounds"][1][2]
        option[SECRET] = option.pop("answer")
        message = self.diagnostic()
        self.assertIn("solution.people.suspect_2.rounds.1.2", message)
        self.assertIn("missing required fields answer", message)
        self.assertIn("unexpected fields at member indices 3", message)

    def test_types_and_counts_are_distinct(self):
        person = self.solution["people"]["suspect_3"]
        person["rounds"][2] = {}
        self.assertIn("suspect_3.rounds.2: expected array, got object", self.diagnostic())
        person["rounds"][2] = []
        self.assertIn("suspect_3.rounds.2: expected 3 entries, got 0", self.diagnostic())
        person["age"] = True
        self.assertIn("suspect_3.age: expected integer, got boolean", self.diagnostic())

    def test_reference_reasons(self):
        link = self.solution["links"]["clue_4"]
        for ids, expected in (([], "at least one"), ([None], "expected string"),
                              ([SECRET], "unknown event"), (["event_001"]*2, "duplicate event")):
            with self.subTest(expected):
                link["event_ids"] = ids
                message = self.diagnostic()
                self.assertIn("solution.links.clue_4.event_ids", message)
                self.assertIn(expected, message)

    def set_timeline_length(self, count):
        template = self.solution["timeline"][0]
        events = [
            dict(deepcopy(template), id=f"event_{n:03d}", time=f"1946-05-11T15:{n:02d}:00")
            for n in range(1, count + 1)
        ]
        self.solution.update(timeline=events, death_event_id=events[-1]["id"],
                             time_of_death=events[-1]["time"])

    def test_two_timeline_events_rejected(self):
        self.set_timeline_length(2)
        self.assertEqual(self.diagnostic(), "solution.timeline: expected 3-12 entries, got 2")

    def test_three_timeline_events_accepted(self):
        self.set_timeline_length(3)
        self.assertEqual(validate_complete(self.case, self.config), {})

    def test_four_timeline_events_accepted(self):
        self.set_timeline_length(4)
        self.assertEqual(validate_complete(self.case, self.config), {})

    def test_twelve_timeline_events_accepted(self):
        self.set_timeline_length(12)
        self.assertEqual(validate_complete(self.case, self.config), {})

    def test_thirteen_timeline_events_rejected(self):
        self.set_timeline_length(13)
        self.assertEqual(self.diagnostic(), "solution.timeline: expected 3-12 entries, got 13")

    def test_chronology_and_conflicting_placements(self):
        first, second = self.solution["timeline"][:2]
        for time, expected in ((SECRET, "YYYY-MM-DD"), ("1945-01-01T00:00:00", "year differs"),
                               ("1946-05-11T14:59:00", "precedes previous")):
            second["time"] = time
            self.assertIn("solution.timeline.1.time", self.diagnostic())
            self.assertIn(expected, self.diagnostic())
        second.update(time=first["time"], location=SECRET)
        self.assertIn("solution.timeline.1.participant_ids.0", self.diagnostic())
        self.assertIn("solution.timeline.0.location", self.diagnostic())

    def test_private_text_copy_identifies_both_fields_only(self):
        self.case["introduction"] = "York 1946. " + SECRET
        self.solution["people"]["suspect_3"]["rounds"][2][1]["answer"] = SECRET
        self.case["clues"][1]["observation"] = SECRET
        message = self.diagnostic()
        self.assertIn("clues.1.observation", message)
        self.assertIn("suspect_3.rounds.2.1.answer", message)

    def test_diagnostics_do_not_change_correction_inputs(self):
        self.case["clues"][0]["image_id"] = SECRET
        self.case["suspects"][1]["profile"] = " ".join([SECRET] * 36)
        self.solution["people"]["suspect_2"]["rounds"][0][2]["answer"] = False
        before = deepcopy(self.case)
        details = {}
        issues = validate_complete(self.case, self.config, diagnostics=details)
        self.assertEqual(self.case, before)
        self.assertEqual(issues, validate_complete(self.case, self.config))
        self.assertEqual(set(issues), set(details))
        self.assertIn("suspects.1.profile", details)
        self.assertEqual(issues["solution.people.suspect_2.rounds.0.2.answer"], "Provide nonempty dialogue.")
        self.assertIn("expected string, got boolean", str(details))
        self.assertIn("unknown catalogue ID", str(details))
        self.assertNotIn(SECRET, str(details))

    def test_json_policy_paths(self):
        for raw, message in [('{"solution":{"year":1,"year":2}}', "JSON.solution: duplicate key"),
                             ('{"suspects":[{"age":2.5}]}', "JSON.suspects.0.age: fractional"),
                             ('{"'+SECRET+'":NaN}', "JSON.[member 0]: non-finite")]:
            with self.assertRaises(CaseError) as raised:
                strict_json(raw)
            self.assertIn(message, str(raised.exception))
            self.assertNotIn(SECRET, str(raised.exception))

    def test_review_path_and_citation(self):
        result = approval()
        result["question_ids"][1] = "s1r1q2"
        with self.assertRaisesRegex(CaseError, "review.question_ids.1: suspect_1 expected round index 1"):
            review(self.case, result)
        result = dict(approval(), support="clue_1 and s1r1q2")
        with self.assertRaisesRegex(CaseError, "question citation absent"):
            review(self.case, result)


class EndpointDiagnostics(TestCase):
    def setUp(self):
        self.enterContext(patch("detective.generation.pipeline.configure", return_value=configuration()))
        self.enterContext(patch("detective.views.get_provider_name", return_value="groq"))
        self.client_mock = self.enterContext(patch("detective.views.create_llm")).return_value
        self.case = complete(create_test_case_data())
        self.case["solution"]["actual_sequence"] = SECRET
        self.blocked = dict(approval(), verdict="FAIL", issues=[
            dict(severity="blocking", path="introduction", reason=SECRET, fix=SECRET)])

    def failed(self, stage, replies, public="Generated case failed validation. Try again."):
        self.client_mock.invoke.side_effect = replies
        with self.assertLogs("detective.views", level="INFO") as captured:
            result = self.client.post(reverse("generate_case"))
        self.assertEqual(result.status_code, 502)
        self.assertEqual(result.json(), {"error": public})
        self.assertFalse(Case.objects.exists())
        logs = " ".join(captured.output)
        self.assertNotIn(SECRET, logs)
        self.assertIn("stage="+stage+":", logs)
        return logs

    def test_stage_and_safe_finish_reason(self):
        self.case["solution"]["timeline"][2]["time"] = SECRET
        item = response(self.case)
        item.response_metadata = {"finish_reason":"stop", "extra":SECRET}
        logs = self.failed("validation", [item])
        self.assertIn("'finish_reason': 'stop'", logs)
        self.assertIn("solution.timeline.2.time", logs)

    def test_truncation_and_untrusted_metadata(self):
        for reason, logged in (("length","length"), ("MAX_TOKENS","MAX_TOKENS"),
                               (SECRET, "unrecognized")):
            item = response(approval())
            item.response_metadata = {"finish_reason":reason}
            logs = self.failed("verification", [response(self.case), item],
                               "AI returned invalid JSON. Try again.")
            self.assertIn(f"'finish_reason': '{logged}'", logs)

    def test_correction_and_application(self):
        replies = [response(self.case), response(self.blocked)]
        logs = self.failed("correction", replies+[response("{" + SECRET)],
                           "AI returned invalid JSON. Try again.")
        self.assertIn("malformed JSON at line 1", logs)
        logs = self.failed("correction_application", replies+[response({SECRET:SECRET})])
        self.assertIn("correction: missing required fields introduction", logs)
        self.assertIn("unexpected fields", logs)

    def test_revalidation_and_reverification(self):
        replies = [response(self.case), response(self.blocked)]
        logs = self.failed("revalidation", replies+[response({"introduction": SECRET})])
        self.assertIn("revalidation_issues", logs)
        self.assertIn("missing solution.year", logs)
        self.assertIn("after the single correction attempt", logs)
        logs = self.failed("reverification", replies+[
            response({"introduction":"York, 1946. A fresh account."}), response(self.blocked)])
        self.assertIn("'blockers': ['introduction']", logs)
        self.assertEqual(logs.count("'finish_reason': 'STOP'"), 4)

    def test_protected_and_unknown_reviewer_paths(self):
        self.blocked["issues"][0]["path"] = "solution.culprit_id"
        logs = self.failed("verification", [response(self.case), response(self.blocked)])
        self.assertIn("solution.culprit_id", logs)
        self.assertIn("protected field", logs)
        self.blocked["issues"][0]["path"] = "solution."+SECRET
        logs = self.failed("verification", [response(self.case), response(self.blocked)])
        self.assertIn("review.issues.0.path segment 1: field does not exist", logs)
