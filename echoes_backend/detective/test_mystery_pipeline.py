"""Contract tests with scripted providers. No claims about story quality."""
import json
from copy import deepcopy
from unittest.mock import Mock, patch

from django.test import Client, TestCase
from django.urls import reverse

from .models import Case
from .generation.case_validation import CaseError, validate_case, validate_complete
from .generation.mystery_prompt import review_prompt, schema
from .generation.pipeline import normalize_case_structure, normalize_timeline, repair
from .imageCatalogue import EVIDENCE_IMAGE_CATALOGUE
from .mystery_fixture import approval, complete, configuration, response
from .tests import create_test_case_data
from .views import build_public_data


def rejection(path="solution.people.suspect_1.rounds.0.0.answer"):
    return dict(verdict="FAIL", issues=[dict(severity="blocking", path=path,
                reason="private-review-marker", fix="Align with the earlier statement.")],
                evidence_ids=[], question_ids=[], support="No defensible path yet.")


class MysteryTests(TestCase):
    def setUp(self):
        self.config = self.enterContext(patch("detective.generation.pipeline.configure",
                                              return_value=configuration()))
        self.enterContext(patch("detective.views.get_provider_name", return_value="groq"))
        self.client_factory = self.enterContext(patch("detective.views.create_llm"))
        self.model = self.client_factory.return_value
        self.case = complete(create_test_case_data())
        self.truth = self.case["solution"]
        self.rounds = self.truth["people"]["suspect_1"]["rounds"]
        self.path = "solution.people.suspect_1.rounds.0.0.answer"
        self.change = {self.path: "I needed the loan, but could never admit it."}

    def request_case(self, replies, expected, calls):
        self.model.invoke.reset_mock()
        self.model.invoke.side_effect = [response(v) if isinstance(v, (str, dict)) else v for v in replies]
        before = Case.objects.count()
        with self.assertLogs("detective.views", level="INFO") as logs:
            result = self.client.post(reverse("generate_case"), {}, content_type="application/json")
        self.logs = " ".join(logs.output)
        self.assertEqual(result.status_code, expected, result.content)
        self.assertEqual(self.model.invoke.call_count, calls)
        self.assertLessEqual(calls, 4)
        self.assertEqual(Case.objects.count(), before + int(expected == 201))
        for marker in ("private-review-marker", "Private reconstruction", "server credential",
                       "My recollection", "I needed the loan", "The claimed alibi is false."):
            self.assertNotIn(marker, self.logs + result.content.decode())
        if expected != 201:
            self.assertEqual(set(result.json()), {"error"})
        return result.json()

    def accepted(self):
        return self.request_case([self.case, approval()], 201, 2)["id"]

    def test_three_four_five_complete_with_deliberate_lie(self):
        for size in (3,4,5):
            self.config.return_value = configuration(size)
            case = complete(create_test_case_data(), size)
            case["solution"]["culprit_id"] = f"suspect_{size}"
            public = self.request_case([case, approval(size)], 201, 2)
            self.assertEqual(len(public["suspects"]), size)
            self.assertEqual(Case.objects.get(pk=public["id"]).solution, case["solution"])
            self.assertEqual(self.client.get(reverse("get_case", args=[public["id"]])).json(), public)
            self.assertIn("The claimed alibi is false.", self.model.invoke.call_args.args[0])
            self.assertNotIn("rounds", json.dumps(public))

    def test_structural_counts(self):
        for key in ("suspects","clues"):
            bad = deepcopy(self.case)
            bad[key].pop()
            self.request_case([bad], 502, 1)

    def test_artwork_and_demographics(self):
        bad = deepcopy(self.case)
        bad["suspects"][0]["image_id"] = "invalid"
        self.request_case([bad], 502, 1)
        bad = deepcopy(self.case)
        bad["clues"][0]["image_id"] = "invalid"
        with self.assertRaisesRegex(CaseError, "Invalid evidence image ID"):
            validate_case(bad)
        self.request_case([bad, {}], 502, 2)
        self.truth["people"]["suspect_1"]["age"] += 1
        self.request_case([self.case], 502, 1)

    def test_repair_image_with_already_correct_description(self):
        pool = self.config.return_value.art.evidence_image_ids
        outside = next(key for key in EVIDENCE_IMAGE_CATALOGUE if key not in pool)
        original = self.case["clues"][1]
        for invalid in ("selected", outside, self.case["clues"][0]["image_id"]):
            with self.subTest(image_id=invalid):
                bad = deepcopy(self.case)
                bad["clues"][1]["image_id"] = invalid
                change = {"clues.1.image_id": original["image_id"],
                          "clues.1.description": original["description"]}
                result = self.request_case([bad, change, approval()], 201, 3)
                self.assertEqual(result["clues"], self.case["clues"])
                self.assertEqual(Case.objects.get(pk=result["id"]).public_data["clues"], result["clues"])
                correction = self.model.invoke.call_args_list[1].args[0]
                self.assertIn(json.dumps(pool, separators=(",", ":")), correction)
                self.assertEqual(set(json.loads(correction.split("\nIssues:\n")[1])), set(change))
                self.assertIn("Critically review", self.model.invoke.call_args.args[0])

    def test_invalid_artwork_patch_cannot_reach_review(self):
        bad = deepcopy(self.case)
        bad["clues"][0]["image_id"] = "selected"
        pool = self.config.return_value.art.evidence_image_ids
        outside = next(key for key in EVIDENCE_IMAGE_CATALOGUE if key not in pool)
        for key in ("invented", outside, self.case["clues"][1]["image_id"]):
            with self.subTest(replacement=key):
                description = (EVIDENCE_IMAGE_CATALOGUE[key]["description"]
                               if key in (outside, self.case["clues"][1]["image_id"])
                               else "Incorrect description.")
                self.request_case([bad, {"clues.0.image_id": key,
                                         "clues.0.description": description}], 502, 2)

    def test_repaired_image_receives_catalogue_description_before_review(self):
        clue = self.case["clues"][0]
        replacement = clue["image_id"]
        clue["image_id"] = "selected"
        patch = {"clues.0.image_id": replacement, "clues.0.description": "Incorrect description."}
        self.request_case([self.case, patch, approval()], 201, 3)
        self.assertNotIn("Incorrect description.", self.model.invoke.call_args.args[0])
        self.assertEqual(Case.objects.get().public_data["clues"][0]["description"],
                         EVIDENCE_IMAGE_CATALOGUE[replacement]["description"])

    def test_artwork_patch_must_change_something_and_stay_in_scope(self):
        self.case["clues"][0]["image_id"] = "selected"
        issues = validate_complete(self.case, self.config.return_value)
        unchanged = {"clues.0.image_id": "selected",
                     "clues.0.description": self.case["clues"][0]["description"]}
        with self.assertRaisesRegex(CaseError, "Correction did not change any fields"):
            repair(self.case, issues, unchanged)
        with self.assertRaises(CaseError):
            repair(self.case, issues, dict(unchanged, **{"clues.1.image_id": "other"}))
        with self.assertRaises(CaseError):
            repair(self.case, issues, {"clues.0.image_id": "other"})

    def test_repair_multiple_images_and_descriptions_in_one_attempt(self):
        bad = deepcopy(self.case)
        patch_data = {}
        for i in (0, 2):
            bad["clues"][i].update(image_id="unknown", description="Wrong exhibit.")
            for field in ("image_id", "description"):
                patch_data[f"clues.{i}.{field}"] = self.case["clues"][i][field]
        result = self.request_case([bad, patch_data, approval()], 201, 3)
        self.assertEqual(result["clues"], self.case["clues"])

    def test_missing_round_option_answer(self):
        for kind in ("round", "option", "answer"):
            bad = deepcopy(self.case)
            rounds = bad["solution"]["people"]["suspect_1"]["rounds"]
            if kind == "round":
                rounds.pop()
            elif kind == "option":
                rounds[0].pop()
            else:
                del rounds[0][0]["answer"]
            self.request_case([bad], 502, 1)

    def test_duplicate_question_id(self):
        self.rounds[0][1]["id"] = self.rounds[0][0]["id"]
        self.request_case([self.case], 502, 1)

    def test_bad_references(self):
        for changes in (dict(culprit_id="nobody"),dict(evidence_ids=["clue_0"]),
                        dict(death_event_id="event_000")):
            bad = deepcopy(self.case)
            bad["solution"].update(changes)
            self.request_case([bad], 502, 1)
        self.truth["links"]["clue_1"]["event_ids"] = ["event_999"]
        self.request_case([self.case], 502, 1)

    def test_confirmed_locations_conflict_including_witness(self):
        first, second = self.truth["timeline"][:2]
        second.update(time=first["time"], location="Harbour", participant_ids=["suspect_2"],
                      witness_ids=["suspect_1"])
        self.request_case([self.case], 502, 1)

    def test_wrong_year_or_invalid_time(self):
        for time in ("1950-05-11T15:01:00", "15:01", "1946-02-30T15:00:00", None):
            self.truth["timeline"][0]["time"] = time
            self.request_case([self.case], 502, 1)

    def test_timeline_sort_preserves_equal_time_order(self):
        events = self.truth["timeline"]
        events[0]["time"] = "1946-05-11T15:04:00"
        with self.assertRaisesRegex(CaseError, "precedes previous confirmed event"):
            validate_complete(self.case, self.config.return_value)
        self.request_case([self.case, approval()], 201, 2)
        saved = Case.objects.get().solution
        self.assertEqual([event["description"] for event in saved["timeline"]],
                         [events[i]["description"] for i in (1, 2, 0, 3, 4)])
        self.assertEqual(saved["links"]["clue_1"]["event_ids"], ["event_003"])

    def test_ordered_timeline_unchanged(self):
        before = deepcopy(self.case)
        self.assertEqual(normalize_timeline(self.case), before)
        self.assertEqual(self.case, before)

    def test_shuffled_event_objects_keep_original_references(self):
        before = deepcopy(self.case)
        self.truth["timeline"].reverse()
        self.assertEqual(normalize_timeline(self.case), before)

    def test_timeline_remaps_death_and_all_clue_references_through_correction(self):
        events = self.truth["timeline"]
        events[0].update(time="1946-05-11T15:06:00", location="Station",
                         participant_ids=["suspect_2"], witness_ids=["suspect_3"])
        self.truth["links"]["clue_2"]["event_ids"] = ["event_005", "event_001", "event_003"]
        before = deepcopy(self.case)
        normalized = normalize_timeline(self.case)
        self.assertEqual(self.case, before)
        self.assertEqual(normalize_timeline(normalized), normalized)
        expected = normalized["solution"]
        self.assertEqual(expected["timeline"], [
            dict(event, id=f"event_{i:03d}")
            for i, event in enumerate(events[1:] + events[:1], 1)
        ])
        self.assertEqual(expected["death_event_id"], "event_004")
        self.assertEqual(expected["time_of_death"], events[-1]["time"])
        for key, link in expected["links"].items():
            ids = ["event_004", "event_005", "event_002"] if key == "clue_2" else ["event_005"]
            self.assertEqual(link, dict(self.truth["links"][key], event_ids=ids))
        self.request_case([self.case, rejection(), self.change, approval()], 201, 4)
        for index in (1, 3):
            prompt = self.model.invoke.call_args_list[index].args[0]
            reviewed = json.loads(prompt.split("\nCase:\n")[1])["solution"]
            for key in ("timeline", "links", "death_event_id", "time_of_death"):
                self.assertEqual(reviewed[key], expected[key])
        saved = Case.objects.get().solution
        self.assertEqual(saved["timeline"], expected["timeline"])
        self.assertEqual(saved["links"], expected["links"])
        self.assertEqual(saved["death_event_id"], "event_004")

    def test_sort_cannot_mask_invalid_event_data_or_references(self):
        self.truth["timeline"][0]["time"] = "1946-05-11T15:06:00"
        for problem in ("duplicate ID", "unknown ID", "missing time", "invalid time",
                        "unknown death", "unknown link", "duplicate link"):
            with self.subTest(problem=problem):
                case = deepcopy(self.case)
                solution = case["solution"]
                event = solution["timeline"][1]
                if problem == "duplicate ID":
                    event["id"] = "event_001"
                elif problem == "unknown ID":
                    event["id"] = "event_099"
                elif problem == "missing time":
                    del event["time"]
                elif problem == "invalid time":
                    event["time"] = "1946-05-11T15:2:00"
                elif problem == "unknown death":
                    solution["death_event_id"] = "event_099"
                elif problem == "unknown link":
                    solution["links"]["clue_5"]["event_ids"] = ["event_099"]
                else:
                    solution["links"]["clue_5"]["event_ids"] = ["event_001"] * 2
                before = deepcopy(case)
                self.assertEqual(normalize_timeline(case), before)
                self.request_case([case], 502, 1)

    def test_sort_preserves_conflicting_participant_locations(self):
        events = self.truth["timeline"]
        events[0].update(time=events[3]["time"], location="Harbour")
        self.request_case([self.case], 502, 1)
        self.assertIn("confirmed location conflicts", self.logs)

    def test_sort_does_not_repair_death_timestamp_or_participation(self):
        self.truth["timeline"][0]["time"] = "1946-05-11T15:06:00"
        bad = deepcopy(self.case)
        bad["solution"]["time_of_death"] = "1946-05-11T15:06:00"
        self.request_case([bad], 502, 1)
        self.assertIn("differs from solution.time_of_death", self.logs)
        self.truth["timeline"][-1]["participant_ids"] = ["suspect_1"]
        self.request_case([self.case], 502, 1)
        self.assertIn("death event must include victim", self.logs)

    def test_fail_cannot_replace_culprit(self):
        self.request_case([self.case, rejection("solution.culprit_id")], 502, 2)

    def test_malformed_reviewer(self):
        for value in ("{", "NaN", '{"verdict":"PASS","verdict":"FAIL"}',
                      {"verdict":"PASS"}, dict(approval(), issues=rejection()["issues"]),
                      dict(approval(), verdict="FAIL"), dict(approval(), confidence=1)):
            self.request_case([self.case,value], 502, 2)

    def test_citations_and_exclusive_choices(self):
        for value in (dict(approval(), evidence_ids=["clue_9"]), dict(approval(), support="Sounds fine"),
                      dict(approval(), support="clue_1 and s1r1q2"), dict(approval(), question_ids=[])):
            self.request_case([self.case,value], 502, 2)
        for invalid in ("s1r1q1","s1r1q2","s9r2q1"):
            value = approval()
            value["question_ids"][1] = invalid
            self.request_case([self.case,value], 502, 2)

    def test_provider_error_metrics_include_only_integer_status(self):
        sleep = self.enterContext(patch("detective.generation.pipeline.sleep"))
        for status in (429, "429", None):
            with self.subTest(status=status):
                error = RuntimeError("server credential")
                error.status_code = status
                # Keep the one-attempt diagnostics contract with a delay above the hard cap.
                error.response = Mock(headers={"Retry-After": "999"})
                self.request_case([error], 502, 1)
                sleep.assert_not_called()
                self.assertIn("provider_error_type", self.logs)
                self.assertIn("RuntimeError", self.logs)
                self.assertEqual("provider_status_code" in self.logs, status == 429)
                if status == 429:
                    self.assertIn("429", self.logs)

    def test_reviewer_timeout_and_truncation(self):
        self.request_case([self.case, TimeoutError("server credential")], 502, 2)
        self.assertIn("provider_error", self.logs)
        truncated = response(approval())
        truncated.response_metadata["finish_reason"] = "length"
        self.request_case([self.case, truncated], 502, 2)

    def test_structural_correction_and_review(self):
        original = self.case["suspects"][0]["profile"]
        self.case["suspects"][0]["profile"] = " ".join(["word"] * 36)
        self.request_case([self.case, {"suspects.0.profile":original}, approval()], 201, 3)
        self.assertEqual(Case.objects.get().public_data["suspects"][0]["profile"], original)
        self.assertIn("at most 35 words", self.model.invoke.call_args_list[1].args[0])

    def test_second_repair_forbidden_even_after_structural_fix(self):
        self.rounds[0][0]["answer"] = ""
        self.request_case([self.case,self.change,rejection()], 502, 3)

    def test_targeted_correction_and_reverification(self):
        result = self.request_case([self.case,rejection(),self.change,approval()], 201, 4)
        calls = self.model.invoke.call_args_list
        self.assertIn("private-review-marker", calls[2].args[0])
        self.assertIn("I needed the loan", calls[3].args[0])
        self.rounds[0][0]["answer"] = self.change[self.path]
        self.assertEqual(Case.objects.get(pk=result["id"]).solution, self.truth)
        self.assertIn("reverification", self.logs)
        self.assertNotIn("private-review-marker", self.client.get(reverse("get_case",args=[result["id"]])).content.decode())

    def test_wrong_patch_or_failure(self):
        for patch_data in ({}, dict(self.change, title="Unrequested"), {self.path:""},
                           {"solution.culprit_id":"suspect_2"}, RuntimeError("server credential")):
            self.request_case([self.case,rejection(),patch_data], 502, 3)

    def test_failed_second_structure_check(self):
        self.request_case([self.case, rejection("suspects.0.profile"),
                           {"suspects.0.profile": "x" * 231}], 502, 3)

    def test_failed_reverification_never_persists_or_loops(self):
        for last in (rejection(), "bad", TimeoutError("server credential")):
            self.request_case([self.case,rejection(),self.change,last],502,4)

    def test_misplaced_people_reach_review_and_storage(self):
        case = deepcopy(self.case)
        case["people"] = case["solution"].pop("people")
        self.request_case([case, approval()], 201, 2)
        reviewed = json.loads(self.model.invoke.call_args.args[0].split("\nCase:\n")[1])
        self.assertNotIn("people", reviewed)
        self.assertEqual(reviewed["solution"]["people"], self.truth["people"])
        self.assertEqual(Case.objects.get().solution, self.truth)

    def test_misplaced_links_preserve_references(self):
        case = deepcopy(self.case)
        case["links"] = case["solution"].pop("links")
        self.request_case([case, approval()], 201, 2)
        self.assertEqual(Case.objects.get().solution["links"], self.truth["links"])

    def test_all_solution_fields_can_move_together_idempotently(self):
        case = deepcopy(self.case)
        fields = schema()["solution"]
        self.assertEqual(set(fields), set(self.truth))
        for key in fields:
            case[key] = case["solution"].pop(key)
        originals = {key: case[key] for key in fields}
        normalized = normalize_case_structure(case)
        self.assertEqual(normalized, self.case)
        for key, value in originals.items():
            self.assertIs(normalized["solution"][key], value)
        self.assertEqual(normalize_case_structure(normalized), self.case)
        self.assertEqual(validate_complete(normalized, self.config.return_value), {})

    def test_duplicate_solution_fields_remain_rejected(self):
        for nested in (self.truth["people"], {"different": True}, {}, None):
            with self.subTest(destination=type(nested).__name__, identical=nested == self.truth["people"]):
                case = deepcopy(self.case)
                case["people"] = case["solution"]["people"]
                case["solution"]["people"] = deepcopy(nested)
                before = deepcopy(case)
                self.assertEqual(normalize_case_structure(case), before)
                self.request_case([case], 502, 1)
                self.assertIn("case: unexpected fields", self.logs)

    def test_unrecognized_root_fields_still_fail_after_relocation(self):
        for key in ("unknown", "selected", "accused_id", "rounds"):
            with self.subTest(key=key):
                case = deepcopy(self.case)
                case["people"] = case["solution"].pop("people")
                case[key] = "private-review-marker"
                normalized = normalize_case_structure(deepcopy(case))
                self.assertEqual(normalized, self.case | {key: case[key]})
                self.request_case([case], 502, 1)
                self.assertIn("case: unexpected fields", self.logs)

    def test_valid_case_structure_unchanged(self):
        before = deepcopy(self.case)
        self.assertEqual(normalize_case_structure(self.case), before)
        self.assertEqual(self.case, before)

    def test_missing_or_invalid_solution_is_never_reconstructed(self):
        for replacement in ({}, {"solution": None}, {"solution": []}, {"solution": "invalid"}):
            with self.subTest(replacement=replacement):
                case = deepcopy(self.case)
                case.update(case.pop("solution"))
                case.update(replacement)
                before = deepcopy(case)
                self.assertEqual(normalize_case_structure(case), before)
                self.request_case([case], 502, 1)

    def test_relocated_fields_remain_private_on_generation_and_retrieval(self):
        case = deepcopy(self.case)
        for key in ("people", "links", "actual_sequence", "culprit_id", "timeline", "explanation"):
            case[key] = case["solution"].pop(key)
        public = self.request_case([case, approval()], 201, 2)
        expected = {key: value for key, value in self.case.items() if key != "solution"}
        expected["id"] = public["id"]
        self.assertEqual(public, expected)
        self.assertEqual(Client().get(reverse("get_case", args=[public["id"]])).json(), expected)
        saved = Case.objects.get()
        self.assertEqual(saved.public_data, build_public_data(self.case))
        self.assertEqual(saved.solution, self.truth)

    def test_duplicate_json_and_unauthorized_solution_fields(self):
        self.request_case(['{"a":1,"a":2}'],502,1)
        self.truth["accused_id"] = "suspect_2"
        self.request_case([self.case],502,1)

    def test_only_creating_session_can_play(self):
        pk = self.accepted()
        other = Client()
        self.assertEqual(other.get(reverse("get_case",args=[pk])).status_code,200)
        self.assertEqual(other.get(reverse("investigation",args=[pk])).status_code,404)
        for action in ("interrogate","accuse"):
            self.assertEqual(other.post(reverse(action,args=[pk]),{},content_type="application/json").status_code,404)

    def test_round_lock_journal_and_final_reveal(self):
        pk = self.accepted()
        def state():
            return self.client.get(reverse("investigation",args=[pk])).json()
        def choose(qid):
            return self.client.post(reverse("interrogate",args=[pk]),{"question_id":qid},content_type="application/json")
        self.assertNotIn("answer",json.dumps(state()))
        self.assertEqual(choose("s1r2q1").status_code,409)
        for r in (1,2,3):
            for s in (1,2,3):
                qid = f"s{s}r{r}q2"
                result = choose(qid)
                self.assertEqual(result.status_code,200)
                self.assertEqual(result.json()["id"],qid)
                self.assertEqual(result.json()["emotion"],"neutral")
                self.assertEqual(choose(f"s{s}r{r}q1").status_code,409)
        before = state()
        self.assertEqual(len(before["journal"]),9)
        self.assertFalse(before["available"])
        self.assertNotIn("solution",before)
        self.assertNotIn("s1r1q1",json.dumps(before))
        url = reverse("accuse",args=[pk])
        self.assertEqual(self.client.post(url,{"suspect_id":"invalid"},content_type="application/json").status_code,400)
        reveal = self.client.post(url,{"suspect_id":"suspect_2"},content_type="application/json").json()
        self.assertFalse(reveal["correct"])
        self.assertEqual(reveal["culprit_id"],"suspect_1")
        self.assertNotIn("people",reveal)
        self.assertEqual(state()["solution"],reveal)
        self.assertEqual(choose("s1r1q1").status_code,409)
        self.assertEqual(self.client.post(url,{"suspect_id":"suspect_1"},content_type="application/json").status_code,409)
        self.assertNotIn("solution",self.client.get(reverse("get_case",args=[pk])).json())
        self.assertEqual(self.model.invoke.call_count,2)

    def test_legacy_generation_cannot_skip_review(self):
        self.request_case([create_test_case_data()], 502, 1)

    def test_short_private_truth_embedded_in_clue_is_rejected_and_redacted(self):
        for field in ("explanation", "actual_sequence"):
            with self.subTest(field=field):
                case = deepcopy(self.case)
                case["solution"][field] = "Morgan killed Evans."
                case["clues"][0]["observation"] = "A note reads: MORGAN  killed\nEvans."
                body = self.request_case([case], 502, 1)
                self.assertIn(f"clues.0.observation: contains private text from solution.{field}", self.logs)
                self.assertNotIn("morgan", (self.logs + str(body)).casefold())

    def test_distinctive_embedded_answers_are_rejected(self):
        for answer in ("Crimson ledger.", "Morgan took silver.", "The ledger is under the staircase."):
            with self.subTest(answer=answer):
                self.rounds[0][0]["answer"] = answer
                self.case["clues"][0]["observation"] = "Written in pencil: " + answer.upper()
                body = self.request_case([self.case], 502, 1)
                self.assertIn(self.path, self.logs)
                self.assertNotIn(answer.casefold(), (self.logs + str(body)).casefold())

    def test_common_answers_can_occur_in_public_prose(self):
        for row, replies in zip(self.rounds, (("Yes.", "No", "I don't know."),
                                              ("I don’t know!", "No idea.", "Library"))):
            for item, reply in zip(row, replies):
                item["answer"] = reply
        self.case["clues"][0]["observation"] = (
            "The library form reads yes, no, I don't know, I don’t know or no idea.")
        self.request_case([self.case, approval()], 201, 2)

    def test_private_phrase_requires_both_word_boundaries(self):
        self.truth["explanation"] = "Red ink."
        self.case["clues"][0]["observation"] = "Faded scarred ink beside red inkpots."
        self.request_case([self.case, approval()], 201, 2)

    def test_compatible_death_locations_reach_reviewer_with_instructions(self):
        self.truth["location"] = "Ravenswood Manor"
        self.truth["timeline"][-1]["location"] = "Library inside Ravenswood Manor"
        self.assertEqual(validate_complete(self.case, self.config.return_value), {})
        self.request_case([self.case, approval()], 201, 2)
        instructions, raw = self.model.invoke.call_args.args[0].split("\nCase:\n")
        solution = json.loads(raw)["solution"]
        self.assertEqual(solution["location"], "Ravenswood Manor")
        self.assertEqual(solution["timeline"][-1]["location"], "Library inside Ravenswood Manor")
        for phrase in ("solution.death_event_id", "solution.location", "compatible descriptions",
                       "a building and a room", "blocking issue"):
            self.assertIn(phrase, instructions)

    def test_blocking_death_location_review_prevents_persistence(self):
        self.truth["location"] = "Garden"
        self.assertEqual(self.truth["timeline"][-1]["location"], "Library")
        result = rejection("solution.location")
        result["issues"][0]["reason"] = "Death event and death location contradict each other."
        self.request_case([self.case, result], 502, 2)
        self.assertIn("verification", self.logs)
        self.assertIn("solution.location", self.logs)

    def test_description_only_repair_erased_by_catalogue_stops_before_reverification(self):
        path = "clues.0.description"
        self.request_case([self.case, rejection(path), {path: "Another description."}], 502, 3)
        self.assertIn("no effective change after artwork normalization", self.logs)
        self.assertNotIn("reverification", self.logs)

    def test_repair_surviving_catalogue_normalization_is_reverified(self):
        path = "clues.0.description"
        review = rejection(path)
        review["issues"].extend(rejection("clues.0.observation")["issues"])
        changes = {path: "Another description.", "clues.0.observation": "A corner is creased."}
        self.request_case([self.case, review, changes, approval()], 201, 4)
        reviewed = json.loads(self.model.invoke.call_args.args[0].split("\nCase:\n")[1])
        clue = reviewed["clues"][0]
        self.assertEqual(clue["description"], self.case["clues"][0]["description"])
        self.assertEqual(clue["observation"], changes["clues.0.observation"])
        self.assertEqual(Case.objects.get().public_data["clues"][0], clue)

    def test_review_matches_public_projection_and_retains_private_context(self):
        for obj in (self.case["victim"], self.case["suspects"][0], self.case["clues"][0]):
            obj["extra"] = "omitted-evidence-marker"
        before = deepcopy(self.case)
        prompt = review_prompt(self.case, self.config.return_value)
        self.assertEqual(self.case, before)
        self.assertNotIn("omitted-evidence-marker", prompt)
        instructions, raw = prompt.split("\nCase:\n")
        payload = json.loads(raw)
        self.assertEqual(payload.pop("solution"), self.truth)
        expected = build_public_data(self.case)
        for key in ("title", "introduction", "crime_scene_description"):
            expected[key] = self.case[key]
        self.assertEqual(payload, expected)
        self.assertIn("initial public data", instructions)
        self.assertIn("Only selected answers", instructions)
        self.assertIn("consistency and path checks only", instructions)
        result = self.request_case([self.case, approval()], 201, 2)
        self.assertEqual(self.model.invoke.call_args.args[0], prompt)
        result.pop("id")
        self.assertEqual(result, expected)

    def test_literal_disclosure_rejected(self):
        for hidden in (self.truth["actual_sequence"], self.rounds[1][0]["answer"]):
            self.case["crime_scene_description"] = hidden
            self.request_case([self.case], 502, 1)

    def test_session_csrf_and_correct_accusation(self):
        self.client = Client(enforce_csrf_checks=True)
        pk = self.accepted()
        state_url = reverse("investigation", args=[pk])
        self.client.get(state_url)
        url = reverse("accuse", args=[pk])
        data = {"suspect_id": "suspect_1"}
        self.assertEqual(self.client.post(url, data, content_type="application/json").status_code, 403)
        result = self.client.post(url, data, content_type="application/json",
                                  HTTP_X_CSRFTOKEN=self.client.cookies["csrftoken"].value)
        self.assertTrue(result.json()["correct"])
        self.assertEqual(self.client.get(state_url).json()["available"], {})

    def test_malformed_interrogation_payload(self):
        pk = self.accepted()
        url = reverse("interrogate", args=[pk])
        for body in ('null', '{}', '{"question_id":"a","question_id":"s1r1q1"}',
                     '{"question_id":true}', '{"question_id":"s1r1q1","answer":"x"}'):
            self.assertEqual(self.client.post(url,body,content_type="application/json").status_code,400)
        self.assertEqual(self.client.get(reverse("investigation",args=[pk])).json()["journal"], [])

    def test_review_minor_only_and_token_accounting(self):
        report = approval()
        report["issues"] = rejection()["issues"]
        report["issues"][0]["severity"] = "minor"
        message = response(report)
        message.usage_metadata = {"input_tokens": 123, "output_tokens": 45}
        self.request_case([self.case, message], 201, 2)
        self.assertIn("'input_tokens': 123", self.logs)
        self.assertIn("'output_tokens': 45", self.logs)
        self.assertIn("'total_tokens': 168", self.logs)
        self.assertNotIn("private-review-marker", json.dumps(Case.objects.get().solution))

    def test_short_suspect_text_needs_no_correction(self):
        self.case["suspects"][0].update(profile="A retired clerk.", alibi="I was reading.")
        self.truth["people"]["suspect_1"]["additional_details"] = "Collects rare stamps."
        self.request_case([self.case, approval()], 201, 2)

    def test_suspect_text_limits(self):
        for path, words, chars in (("suspects.0.profile", 35, 230),
                                   ("suspects.0.alibi", 20, 135),
                                   ("solution.people.suspect_1.additional_details", 20, 135)):
            case = deepcopy(self.case)
            target = (case["suspects"][0] if path.startswith("suspects.")
                      else case["solution"]["people"]["suspect_1"])
            field = path.split(".")[-1]
            with self.subTest(field=field):
                target[field] = "a " * (words - 1) + "b" * (chars - 2 * (words - 1))
                self.assertEqual(validate_complete(case, self.config.return_value), {})
                target[field] += " "
                self.assertIn(path, validate_complete(case, self.config.return_value))
                target[field] = "a " * (words + 1)
                self.assertIn(path, validate_complete(case, self.config.return_value))
                target[field] = "   "
                if field == "additional_details":
                    self.assertIn(path, validate_complete(case, self.config.return_value))
                else:
                    with self.assertRaises(CaseError):
                        validate_complete(case, self.config.return_value)

    def test_question_can_repeat_only_across_suspects(self):
        question = self.rounds[0][0]["question"]
        other = self.truth["people"]["suspect_2"]["rounds"]
        other[0][0]["question"] = question
        self.assertEqual(validate_complete(self.case, self.config.return_value), {})
        other[2][1]["question"] = question.upper() + "!"
        self.assertIn("solution.people.suspect_2.rounds.2.1.question",
                      validate_complete(self.case, self.config.return_value))

    def test_wrong_art_description_normalized_before_review(self):
        clue = self.case["clues"][0]
        expected = clue["description"]
        clue["description"] = "An incompatible object."
        self.assertIn("clues.0.description", validate_complete(self.case, self.config.return_value))
        self.request_case([self.case, approval()], 201, 2)
        self.assertNotIn(clue["description"], self.model.invoke.call_args.args[0])
        self.assertEqual(Case.objects.get().public_data["clues"][0]["description"], expected)

    def test_wrong_emotion_and_duplicate_questions(self):
        self.rounds[0][0]["emotion"] = "guilty"
        self.rounds[0][1]["question"] = self.rounds[0][0]["question"]
        self.request_case([self.case,{}], 502, 2)
        prompt = self.model.invoke.call_args.args[0]
        self.assertIn("rounds.0.0.emotion", prompt)
        self.assertIn("rounds.0.1.question", prompt)
