import ast
import inspect
import uuid
from unittest.mock import patch, MagicMock

from django.test import TestCase, SimpleTestCase
from django.urls import reverse

from . import caseConstraints as rules, imageCatalogue as catalogue
from .models import Case
from .views import validate_case
from .mystery_fixture import approval, complete, configuration, response


# Reusable case fixture

def create_test_case_data():

    return {
        "title": "The Silent Witness",

        "introduction":
            "A detective investigates a mysterious death.",

        "crime_scene_description":
            "A body is found in a library.",

        "victim": {
            "name": "Edward Miller",
            "profile": "A wealthy businessman.",
            "image_id": "VictimImage"
        },

        "suspects": [
            {
                "id": "suspect_1",
                "name": "Alice",
                "profile": "The victim's assistant.",
                "alibi": "Claims she was working.",
                "image_id": "female_young_01"
            },
            {
                "id": "suspect_2",
                "name": "Bob",
                "profile": "The victim's friend.",
                "alibi": "Claims he was sleeping.",
                "image_id": "male_middle_01"
            },
            {
                "id": "suspect_3",
                "name": "Charlie",
                "profile": "The victim's business partner.",
                "alibi": "Claims he was travelling.",
                "image_id": "male_young_02"
            }
        ],

        "clues": [
            {
                "id": f"clue_{i}",
                "name": f"Clue {i}",
                "description": f"Description of clue {i}.",
                "location": "Library",
                "observation": f"Observation of clue {i}.",
                "relevance": f"Relevance of clue {i}.",
                "image_id": image_id
            }
            for i, image_id in enumerate(
                [
                    "pocket_watch_01",
                    "letter_02",
                    "fingerprint_03",
                    "key_02",
                    "jewellery_01"
                ],
                start=1
            )
        ],

        "solution": {
            "culprit_id": "suspect_1",
            "explanation": "Alice committed the crime.",
            "evidence_ids": ["clue_1", "clue_2"]
        }
    }


# Case retrieval tests

class CaseRetrievalTests(TestCase):

    def setUp(self):

        data = create_test_case_data()

        self.case = Case.objects.create(
            title=data["title"],
            introduction=data["introduction"],
            crime_scene_description=data[
                "crime_scene_description"
            ],
            public_data={
                "victim": data["victim"],
                "suspects": data["suspects"],
                "clues": data["clues"]
            },
            solution=data["solution"]
        )

        self.case_id = self.case.id

    def test_retrieve_existing_case(self):

        response = self.client.get(
            reverse("get_case", args=[self.case_id])
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["id"], str(self.case_id))
        self.assertEqual(data["title"], self.case.title)
        self.assertEqual(len(data["suspects"]), 3)
        self.assertEqual(len(data["clues"]), 5)
        self.assertEqual(
            data["victim"]["name"],
            "Edward Miller"
        )

    def test_solution_not_exposed(self):

        response = self.client.get(
            reverse("get_case", args=[self.case_id])
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertNotIn("solution", data)
        self.assertNotIn("culprit_id", data)
        self.assertNotIn("explanation", data)
        self.assertNotIn("evidence_ids", data)

    def test_invalid_case_id(self):

        response = self.client.get(
            "/api/cases/not-a-valid-id/"
        )

        self.assertEqual(response.status_code, 400)

    def test_nonexistent_case(self):

        response = self.client.get(
            reverse("get_case", args=[uuid.uuid4()])
        )

        self.assertEqual(response.status_code, 404)


# Case generation tests

class CaseGenerationTests(TestCase):

    def generate_mock_case(self, generated_data):

        with patch(
            "detective.views.create_llm"
        ) as mock_llm_class:

            mock_llm = MagicMock()

            mock_llm.invoke.side_effect = [response(generated_data), response(approval())]

            mock_llm_class.return_value = mock_llm

            with patch("detective.generation.pipeline.configure", return_value=configuration()), patch.dict(
                "os.environ",
                {"AI_PROVIDER": "gemini", "GOOGLE_API_KEY": "test-key"},
                clear=True,
            ):

                return self.client.post(
                    reverse("generate_case")
                )

    def test_generate_case_successfully(self):

        generated_data = complete(create_test_case_data())

        response = self.generate_mock_case(
            generated_data
        )

        self.assertEqual(response.status_code, 201)

        data = response.json()

        self.assertEqual(
            data["title"],
            generated_data["title"]
        )

        self.assertEqual(len(data["suspects"]), 3)
        self.assertEqual(len(data["clues"]), 5)

        self.assertEqual(
            data["victim"],
            generated_data["victim"]
        )

        self.assertNotIn("solution", data)
        self.assertNotIn("culprit_id", data)
        self.assertNotIn("explanation", data)
        self.assertNotIn("evidence_ids", data)

        saved_case = Case.objects.get(id=data["id"])

        self.assertEqual(
            saved_case.solution,
            generated_data["solution"]
        )

        self.assertEqual(
            saved_case.public_data["victim"],
            generated_data["victim"]
        )

        self.assertEqual(
            saved_case.public_data["suspects"],
            generated_data["suspects"]
        )

        self.assertEqual(
            saved_case.public_data["clues"],
            generated_data["clues"]
        )

    def test_generation_and_retrieval_consistency(self):

        generation_response = self.generate_mock_case(
            complete(create_test_case_data())
        )

        self.assertEqual(
            generation_response.status_code,
            201
        )

        generated_data = generation_response.json()

        retrieval_response = self.client.get(
            reverse(
                "get_case",
                args=[generated_data["id"]]
            )
        )

        self.assertEqual(
            retrieval_response.status_code,
            200
        )

        self.assertEqual(
            generated_data,
            retrieval_response.json()
        )

    def test_invalid_case_not_saved(self):

        generated_data = create_test_case_data()

        del generated_data["victim"]

        response = self.generate_mock_case(
            generated_data
        )

        self.assertEqual(response.status_code, 502)
        self.assertEqual(Case.objects.count(), 0)


# Structural validation tests

class CaseValidationTests(SimpleTestCase):

    def setUp(self):

        self.data = create_test_case_data()

    def test_duplicate_evidence_image_with_distinct_clue_ids(self):
        clues = self.data["clues"]
        self.assertNotEqual(clues[0]["id"], clues[1]["id"])
        clues[1]["image_id"] = clues[0]["image_id"]
        with self.assertRaisesRegex(ValueError, r"^Evidence image must be unique\.$"):
            validate_case(self.data)

    def test_five_variants_of_one_category(self):
        for i, clue in enumerate(self.data["clues"], 1):
            clue["image_id"] = f"pocket_watch_{i:02}"
        self.assertEqual(validate_case(self.data), self.data)

    def test_deprecated_and_malformed_images(self):
        for row, label, values in (
            (self.data["victim"], "victim", ("victim_male", "victim_female")),
            (self.data["suspects"][0], "suspect", ("male_01", "female_02", "female_old_01")),
            (self.data["clues"][0], "evidence", (
                "key", "photograph", "financial_document", "rope", "handgun",
                "key_00", "key_06", "key_1", "key_01x", "missing_01",
            )),
        ):
            for value in values:
                with self.subTest(value=value), patch.dict(row, image_id=value):
                    with self.assertRaisesRegex(ValueError, rf"^Invalid {label} image ID\.$"):
                        validate_case(self.data)

    def test_valid_case(self):
        self.assertEqual(len({c["image_id"] for c in self.data["clues"]}), 5)

        self.assertEqual(
            validate_case(self.data),
            self.data
        )

    def test_missing_victim(self):

        del self.data["victim"]

        with self.assertRaises(ValueError):
            validate_case(self.data)

    def test_invalid_victim_image(self):

        self.data["victim"]["image_id"] = "unknown"

        with self.assertRaisesRegex(ValueError, r"^Invalid victim image ID\.$"):
            validate_case(self.data)

    def test_invalid_suspect_image(self):

        self.data["suspects"][0]["image_id"] = "unknown"

        with self.assertRaisesRegex(ValueError, r"^Invalid suspect image ID\.$"):
            validate_case(self.data)

    def test_invalid_evidence_image(self):

        self.data["clues"][0]["image_id"] = "mobile_phone"

        with self.assertRaisesRegex(ValueError, r"^Invalid evidence image ID\.$"):
            validate_case(self.data)

    def test_duplicate_suspect_portraits(self):

        self.data["suspects"][1]["image_id"] = (
            self.data["suspects"][0]["image_id"]
        )

        with self.assertRaisesRegex(ValueError, r"^Suspect portraits must be unique\.$"):
            validate_case(self.data)

    def test_duplicate_suspect_ids(self):

        self.data["suspects"][1]["id"] = (
            self.data["suspects"][0]["id"]
        )

        with self.assertRaisesRegex(ValueError, r"^Suspect IDs must be unique\.$"):
            validate_case(self.data)

    def test_duplicate_clue_ids(self):

        self.data["clues"][1]["id"] = (
            self.data["clues"][0]["id"]
        )

        with self.assertRaisesRegex(ValueError, r"^Clue IDs must be unique\.$"):
            validate_case(self.data)

    def test_insufficient_suspects(self):

        self.data["suspects"].pop()

        with self.assertRaises(ValueError):
            validate_case(self.data)

    def test_five_suspects_allowed(self):

        for i, image_id in [
            (4, "male_old_02"),
            (5, "female_middle_02")
        ]:

            self.data["suspects"].append({
                "id": f"suspect_{i}",
                "name": f"Suspect {i}",
                "profile": "An acquaintance.",
                "alibi": "Claims to have been elsewhere.",
                "image_id": image_id
            })

        self.assertEqual(
            validate_case(self.data),
            self.data
        )

    def test_excessive_suspects(self):

        self.data["suspects"] *= 2

        with self.assertRaises(ValueError):
            validate_case(self.data)

    def test_invalid_evidence_count(self):

        self.data["clues"].pop()

        with self.assertRaises(ValueError):
            validate_case(self.data)

    def test_missing_evidence_observation(self):

        del self.data["clues"][0]["observation"]

        with self.assertRaises(ValueError):
            validate_case(self.data)

    def test_missing_evidence_relevance(self):

        del self.data["clues"][0]["relevance"]

        with self.assertRaises(ValueError):
            validate_case(self.data)

    def test_invalid_culprit_id(self):

        self.data["solution"]["culprit_id"] = "unknown"

        with self.assertRaisesRegex(ValueError, r"^The solution references an unknown culprit\.$"):
            validate_case(self.data)

    def test_invalid_solution_evidence(self):

        self.data["solution"]["evidence_ids"] = [
            "unknown_clue"
        ]

        with self.assertRaisesRegex(ValueError, r"^The solution references an unknown clue\.$"):
            validate_case(self.data)

    def test_duplicate_solution_evidence(self):

        self.data["solution"]["evidence_ids"] = [
            "clue_1",
            "clue_1"
        ]

        with self.assertRaisesRegex(ValueError, r"^Supporting evidence IDs must be unique\.$"):
            validate_case(self.data)


class ArtworkCatalogueTests(SimpleTestCase):
    def test_evidence_variants_and_content(self):
        evidence = catalogue.EVIDENCE_IMAGE_CATALOGUE
        categories = {
            "knife", "firearm", "broken_glass", "bloodstain", "footprint",
            "fingerprint", "letter", "cigarette", "medicine_bottle", "jewellery",
            "key", "pocket_watch", "drink", "fabric_piece",
        }
        self.assertEqual(len(evidence), 70)
        self.assertEqual(len({key.rsplit("_", 1)[0] for key in evidence}), 14)
        self.assertEqual(set(evidence), {
            f"{category}_{n:02}" for category in categories for n in range(1, 6)
        })
        for key, entry in evidence.items():
            with self.subTest(key=key):
                for field in ("description", "environment"):
                    self.assertIsInstance(entry[field], str)
                    self.assertTrue(entry[field].strip())

    def test_portrait_age_and_content(self):
        portraits = catalogue.SUSPECT_IMAGE_CATALOGUE
        self.assertEqual(len(portraits), 20)
        for key, entry in portraits.items():
            with self.subTest(key=key):
                self.assertRegex(key, r"^(male|female)_(young|middle|old)_[0-9]{2}$")
                self.assertEqual(entry["age_group"], key.split("_")[1])
                self.assertIsInstance(entry["description"], str)
                self.assertTrue(entry["description"].strip())

    def test_derived_constraints_and_victim(self):
        self.assertEqual(rules.EVIDENCE_IMAGE_IDS, tuple(catalogue.EVIDENCE_IMAGE_CATALOGUE))
        self.assertEqual(rules.SUSPECT_IMAGE_IDS, tuple(catalogue.SUSPECT_IMAGE_CATALOGUE))
        self.assertEqual(catalogue.VICTIM_IMAGE_ID, "VictimImage")
        self.assertEqual(rules.VICTIM_IMAGE_IDS, ("VictimImage",))

    def test_no_duplicate_literal_keys_including_nested_fields(self):
        tree = ast.parse(inspect.getsource(catalogue))
        for node in ast.walk(tree):
            if isinstance(node, ast.Dict):
                keys = [ast.literal_eval(key) for key in node.keys]
                self.assertEqual(len(keys), len(set(keys)), f"Dictionary at line {node.lineno}")
