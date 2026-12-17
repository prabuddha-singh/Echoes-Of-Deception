"""Production URLs, real Django sessions and CSRF, scripted AI only."""
from unittest.mock import patch

from django.test import Client, TestCase

from .models import Case
from .mystery_fixture import approval, complete, configuration, response
from .tests import create_test_case_data


class BackendAcceptanceTests(TestCase):
    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        self.other = Client(enforce_csrf_checks=True)
        self.enterContext(patch("detective.views.get_provider_name", return_value="groq"))
        self.enterContext(patch("detective.generation.pipeline.configure", return_value=configuration(5)))
        self.invoke = self.enterContext(patch("detective.views.create_llm")).return_value.invoke
        self.case = complete(create_test_case_data(), 5)
        self.truth = self.case["solution"]
        self.people = self.truth["people"]
        self.answers = {}
        for person in self.people.values():
            for row in person["rounds"]:
                for item in row:
                    item.update(answer=f"Private reply for {item['id']}.", emotion="nervous")
                    self.answers[item["id"]] = item["answer"]

    def generate(self, expected=201):
        self.invoke.side_effect = [response(self.case), response(approval(5))]
        with self.assertLogs("detective.views", level="INFO"):
            result = self.client.post("/api/cases/generate/", {}, content_type="application/json")
        self.assertEqual(result.status_code, expected)
        if expected != 201:
            self.assertEqual(set(result.json()), {"error"})
            self.assertFalse(Case.objects.exists())
            return
        public = result.json()
        self.url = f"/api/cases/{public['id']}/"
        self.assertEqual(Case.objects.get().solution, self.truth)
        self.assertEqual(public, self.client.get(self.url).json())
        self.assertEqual(public, self.other.get(self.url).json())
        self.assertEqual(len(public["clues"]), 5)
        self.assertEqual({p["id"] for p in public["suspects"]}, set(self.people))
        self.assert_private(public, set())
        self.initial = self.state()
        self.assertEqual(self.initial["journal"], [])
        self.assertEqual(set(self.initial["available"]), set(self.people))
        self.assert_private(self.initial, set())

    def state(self):
        return self.client.get(self.url + "investigation/").json()

    def post(self, action, choice, status=200, *, client=None, csrf=True):
        client = client or self.client
        key = "question_id" if action == "interrogate" else "suspect_id"
        headers = {"HTTP_X_CSRFTOKEN": client.cookies["csrftoken"].value} if csrf else {}
        result = client.post(self.url + action + "/", {key: choice},
                             content_type="application/json", **headers)
        self.assertEqual(result.status_code, status)
        if status == 403:
            return
        if status != 200:
            self.assertEqual(set(result.json()), {"error"})
            self.assert_private(result.json(), set())
        return result.json()

    def assert_private(self, data, selected, closed=False):
        for qid, answer in self.answers.items():
            if qid not in selected:
                self.assertNotIn(answer, str(data))
        for marker in ("actual_whereabouts", "concealed_information", "victim_history",
                       "The claimed alibi is false.", "timeline", "links"):
            self.assertNotIn(marker, str(data))
        if not closed:
            for marker in ("culprit_id", "actual_sequence", self.truth["actual_sequence"],
                           self.truth["explanation"]):
                self.assertNotIn(marker, str(data))

    def test_all_rounds_journal_and_victory(self):
        self.generate()
        state = self.initial
        journal = []
        selected = set()
        for turn in range(1, 4):
            for sid, person in self.people.items():
                row = person["rounds"][turn-1]
                self.assertEqual(state["available"][sid], {
                    "round": turn, "questions": [dict(id=q["id"], question=q["question"]) for q in row]})
                item = row[turn-1]
                entry = dict(item, suspect_id=sid, round=turn)
                self.assertEqual(self.post("interrogate", item["id"]), entry)
                selected.add(item["id"])
                journal.append(entry)
                self.post("interrogate", item["id"], 409)
                self.post("interrogate", row[turn % 3]["id"], 409)
                state = self.state()
                self.assertEqual(state["journal"], journal)
                self.assertEqual(set(state["additional_details"]), set(self.people))
                self.assert_private(state, selected)
        self.assertEqual(state["available"], {})
        verdict = self.post("accuse", self.truth["culprit_id"])
        self.assertTrue(verdict["correct"])
        self.assertEqual(verdict["actual_sequence"], self.truth["actual_sequence"])
        self.assertEqual(self.state()["solution"], verdict)
        self.assert_private(self.state(), selected, closed=True)
        self.assert_private(self.client.get(self.url).json(), set())
        self.assertEqual(self.invoke.call_count, 2)

    def test_early_loss_locks_remaining_options(self):
        self.generate()
        wrong = next(s for s in self.people if s != self.truth["culprit_id"])
        verdict = self.post("accuse", wrong)
        self.assertFalse(verdict["correct"])
        self.assertEqual(verdict["culprit_id"], self.truth["culprit_id"])
        closed = self.state()
        self.assertEqual(closed["available"], {})
        self.assertEqual(closed["solution"], verdict)
        self.post("accuse", wrong, 409)
        self.post("accuse", verdict["culprit_id"], 409)
        self.post("interrogate", "s1r1q1", 409)
        self.assertEqual(self.state(), closed)
        self.assert_private(closed, set(), closed=True)

    def test_invalid_actions_and_csrf_leave_journal_intact(self):
        self.generate()
        self.post("interrogate", "s1r1q1", csrf=False, status=403)
        self.post("accuse", "suspect_1", csrf=False, status=403)
        self.assertEqual(self.state(), self.initial)
        self.post("interrogate", "s2r1q1")
        before = self.state()
        for choice in ("s1r2q1", "s2r3q1", "s6r1q1", "missing"):
            self.post("interrogate", choice, 409)
        self.post("accuse", "suspect_6", 400)
        self.assertEqual(self.state(), before)

    def test_other_session_with_valid_csrf_cannot_play_or_read_journal(self):
        self.generate()
        self.post("interrogate", "s1r1q1")
        for closed in (False, True):
            if closed:
                self.post("accuse", "suspect_1")
            result = self.other.get(self.url + "investigation/")
            self.assertEqual(result.status_code, 404)
            self.assertEqual(result.json(), {"error": "Investigation unavailable."})
            self.post("interrogate", "s2r1q1", 404, client=self.other)
            self.post("accuse", "suspect_2", 404, client=self.other)
            self.assert_private(self.other.get(self.url).json(), set())
            self.assertEqual(len(self.state()["journal"]), 1)

    def test_invalid_case_is_not_persisted(self):
        del self.truth["timeline"]
        self.generate(502)
        self.invoke.assert_called_once()

    def test_invalid_uuid(self):
        result = self.client.get("/api/cases/not-a-uuid/")
        self.assertEqual(result.status_code, 400)
        self.assertEqual(result.json(), {"error": "Invalid case id"})
        self.assertEqual(self.client.get("/api/cases/not-a-uuid/investigation/").status_code, 404)
