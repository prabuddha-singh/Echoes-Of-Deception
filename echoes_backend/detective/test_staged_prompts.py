"""Inspect the actual serialized sections of both private generation prompts."""
import json
from copy import deepcopy
from dataclasses import asdict, fields, is_dataclass, replace
from random import Random
from typing import get_args, get_origin, get_type_hints
from unittest import TestCase

from .canonical_test_fixture import ARTWORK, NARRATIVE, mystery_fixture
from .generation.artwork import generate_artwork_configuration
from .generation.canonical_prompt import CanonicalPromptError
from .generation.diversity import generate_narrative_configuration
from .generation.fact_draft import InvestigationFactDraft
from .generation.fact_prompt import build_fact_prompt
from .generation.narrative_draft import NarrativeDraft
from .generation.narrative_prompt import build_narrative_prompt
from .generation.suspect_configuration import SuspectConfiguration, generate_suspect_configurations
from .imageCatalogue import EVIDENCE_IMAGE_CATALOGUE
from .test_narrative_draft import gallery_draft


def gallery_suspects():
    return tuple(
        SuspectConfiguration(s.id, s.image_id, s.gender, s.age, group)
        for s, group in zip(mystery_fixture().suspects, ("middle", "young", "old"), strict=True)
    )


def seeded_inputs(seed):
    rng = Random(seed)
    config = generate_narrative_configuration(rng)
    artwork = generate_artwork_configuration(config.suspect_count, rng)
    return config, artwork, generate_suspect_configurations(artwork, rng)


def section(prompt, heading):
    text = prompt.split(heading + "\n\n", 1)[1]
    value, end = json.JSONDecoder().raw_decode(text)
    if not text[end:].startswith("\n\n"):
        raise AssertionError(f"Unexpected trailing data in {heading}")
    return value


class StagedPromptTests(TestCase):
    def setUp(self):
        self.draft = gallery_draft()
        self.inputs = NARRATIVE, ARTWORK, gallery_suspects()

    def assert_schema(self, schema, kind):
        if is_dataclass(kind):
            names = [f.name for f in fields(kind)]
            self.assertEqual(schema["type"], "object")
            self.assertIs(schema["additionalProperties"], False)
            self.assertCountEqual(schema["required"], names)
            self.assertEqual(set(schema["properties"]), set(names))
            for key, hint in get_type_hints(kind).items():
                self.assert_schema(schema["properties"][key], hint)
        elif get_origin(kind) is list:
            self.assertEqual(schema["type"], "array")
            self.assert_schema(schema["items"], get_args(kind)[0])
        elif get_origin(kind) is dict:
            self.assertEqual(schema["type"], "object")
            self.assert_schema(schema["additionalProperties"], get_args(kind)[1])
        else:
            self.assertEqual(schema, {"type": {str: "string", int: "integer"}[kind]})

    def test_deterministic_context_and_no_mutation(self):
        for inputs in (self.inputs, seeded_inputs(42)):
            config, artwork, suspects = inputs
            before = deepcopy((inputs, self.draft))
            narrative = build_narrative_prompt(*inputs)
            self.assertEqual(narrative, build_narrative_prompt(*inputs))
            prompts = [narrative]
            if config == NARRATIVE:
                investigation = build_fact_prompt(self.draft, *inputs)
                self.assertEqual(investigation, build_fact_prompt(self.draft, *inputs))
                prompts.append(investigation)
            for prompt in prompts:
                self.assertEqual(section(prompt, "NARRATIVE CONFIGURATION"), asdict(config))
                self.assertEqual(section(prompt, "FIXED SUSPECT DEMOGRAPHICS"),
                                 [dict(id=s.id, age=s.age, gender=s.gender) for s in suspects])
                self.assertIn(f"takes place in {config.year}.", prompt)
            self.assertEqual((inputs, self.draft), before)

    def test_narrative_schema_excludes_derived_fields(self):
        schema = section(build_narrative_prompt(*self.inputs), "REQUIRED JSON SCHEMA")
        self.assert_schema(schema, NarrativeDraft)
        suspect = schema["properties"]["suspects"]["items"]["properties"]
        self.assertTrue({"age", "gender", "age_group", "image_id"}.isdisjoint(suspect))
        for key in ("knowledge_fact_ids", "related_fact_ids", "disclosed_fact_ids", "public_fact_disclosure"):
            self.assertNotIn(key, json.dumps(schema))

    def test_narrative_constraints(self):
        prompt = " ".join(build_narrative_prompt(*self.inputs).split())
        for instruction in (
            "The supplied culprit ID is authoritative", "between 5 and 12 chronological timeline events",
            'Exactly one event must have event_type "death"', "match the configured historical year",
            "between 3 and 6 distinct decisive observations", "discoverable through questioning a suspect",
            "Every innocent suspect must have a separate exclusion entry",
            "observations combine to establish one unique culprit", "Do not use modern CCTV",
        ):
            self.assertIn(instruction, prompt)

    def test_investigation_schema_narrative_and_catalogue(self):
        prompt = build_fact_prompt(self.draft, *self.inputs)
        self.assert_schema(section(prompt, "REQUIRED JSON SCHEMA"), InvestigationFactDraft)
        self.assertEqual(section(prompt, "AUTHORITATIVE NARRATIVE FOUNDATION"), self.draft.to_dict())
        selected = section(prompt, "AVAILABLE EVIDENCE ARTWORK")
        self.assertEqual(len(selected), 28)
        self.assertEqual(selected, {k: EVIDENCE_IMAGE_CATALOGUE[k] for k in ARTWORK.evidence_image_ids})
        for key in EVIDENCE_IMAGE_CATALOGUE.keys() - selected.keys():
            self.assertNotIn(f'"{key}"', prompt)

    def test_investigation_constraints_and_destinations(self):
        prompt = " ".join(build_fact_prompt(self.draft, *self.inputs).split())
        for name, target in {
            "introduction": "case_file", "crime_scene": "case_file", "victim_background": "victim",
            "suspect_profile": "an existing suspect ID", "suspect_alibi": "an existing suspect ID",
            "suspect_additional_details": "an existing suspect ID", "evidence": "an existing clue ID",
        }.items():
            self.assertIn(f"{name}: target_id = {target}", prompt)
        for instruction in (
            "Treat that narrative as authoritative", "Do not introduce modern CCTV",
            "Generate exactly five physical evidence items", "between 12 and 25 distinct canonical facts",
            "Every fact must explicitly declare known_by_suspect_ids",
            "Every interrogation-stage fact must be known by at least one suspect",
            "Every suspect-source fact must be known by its declared source suspect",
            "Interrogation and solution_only facts must have an empty public_destinations list",
            "include its own source evidence as a destination",
            "one list for each decisive observation in the authoritative narrative, preserving its order",
            "Every mapped fact must be a required fact",
            "union of all observation mappings must equal the complete set of required facts",
        ):
            self.assertIn(instruction, prompt)

    def test_reject_bad_inputs_before_rendering(self):
        suspects = self.inputs[2]
        for inputs in [
            (replace(NARRATIVE, year=1950), ARTWORK, suspects),
            (NARRATIVE, replace(ARTWORK, evidence_image_ids=()), suspects),
            (NARRATIVE, ARTWORK, suspects[::-1]),
            (NARRATIVE, ARTWORK, (replace(suspects[0], age=True), *suspects[1:])),
        ]:
            with self.subTest(inputs=inputs):
                with self.assertRaises(CanonicalPromptError):
                    build_narrative_prompt(*inputs)
                with self.assertRaises(CanonicalPromptError):
                    build_fact_prompt(self.draft, *inputs)
        with self.assertRaisesRegex(CanonicalPromptError, "timeline: Invalid number of events"):
            build_fact_prompt(replace(self.draft, timeline=[]), *self.inputs)
