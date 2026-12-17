"""Offline integration regressions for deterministic Gallery Duet assembly."""
from copy import deepcopy
from dataclasses import replace
from random import Random
from unittest import TestCase
from unittest.mock import patch

from .canonical_test_fixture import ARTWORK, NARRATIVE, mystery_fixture
from .generation import canonical_assembler as assembler
from .generation.canonical import CanonicalMystery, PublicFactDisclosure, SuspectFactDisclosure
from .generation.canonical_validator import ValidationResult, validate_canonical_mystery
from .generation.fact_draft import PublicDisclosureDestination
from .generation.suspect_configuration import SuspectConfiguration, generate_suspect_configurations
from .test_fact_draft import gallery_facts
from .test_narrative_draft import gallery_draft


class CanonicalAssemblerTests(TestCase):
    def setUp(self):
        self.narrative = gallery_draft()
        self.investigation = gallery_facts(self.narrative)
        self.suspects = tuple(
            SuspectConfiguration(s.id, s.image_id, s.gender, s.age, group)
            for s, group in zip(mystery_fixture().suspects, ("middle", "young", "old"), strict=True)
        )
        self.inputs = dict(
            narrative=self.narrative, investigation=self.investigation,
            configuration=NARRATIVE, artwork=ARTWORK, suspect_configurations=self.suspects,
        )

    def assemble(self):
        result = assembler.assemble_canonical_mystery(**self.inputs)
        self.assertIsInstance(result, CanonicalMystery)
        validation = validate_canonical_mystery(result, NARRATIVE, ARTWORK)
        self.assertTrue(validation.is_valid, validation.errors)
        return result

    def assert_rejected(self, stage, diagnostic, **changes):
        inputs = self.inputs | changes
        before = deepcopy(inputs)
        with self.assertRaises(assembler.CanonicalAssemblyError) as caught:
            assembler.assemble_canonical_mystery(**inputs)
        self.assertEqual(caught.exception.stage, stage)
        self.assertIn(diagnostic, caught.exception.errors)
        self.assertEqual(inputs, before)

    def test_full_gallery_preservation(self):
        expected = mystery_fixture()
        # The draft supplies the full explanation in place of the motive category.
        expected.crime.motive = self.narrative.crime.motive_explanation
        actual = self.assemble()
        self.assertEqual(actual.crime.culprit_id, NARRATIVE.culprit_id)
        self.assertEqual(actual.crime.death_event_id, "event_004")
        self.assertEqual(actual, expected)

    def test_repeatable_and_round_trippable(self):
        before = deepcopy(self.inputs)
        first = self.assemble()
        second = self.assemble()
        self.assertEqual(self.inputs, before)
        self.assertEqual(first, second)
        self.assertEqual(first.to_json(), second.to_json())
        self.assertEqual(CanonicalMystery.from_dict(first.to_dict()), first)
        self.assertEqual(CanonicalMystery.from_json(first.to_json()), first)

    def test_offline_assembly(self):
        with patch("detective.ai_provider.create_llm", side_effect=AssertionError("Provider access")) as provider, \
                patch("socket.socket.connect", side_effect=AssertionError("Network access")) as connect:
            self.assemble()
        provider.assert_not_called()
        connect.assert_not_called()

    def test_generated_demographics_are_authoritative(self):
        configs = generate_suspect_configurations(ARTWORK, Random(17))
        self.inputs["suspect_configurations"] = configs
        for person, config in zip(self.assemble().suspects, configs, strict=True):
            self.assertEqual((person.id, person.image_id, person.age, person.gender),
                             (config.id, config.image_id, config.age, config.gender))

    def test_configuration_count_order_and_duplicates(self):
        first, second, third = self.suspects
        for configs in (self.suspects[:-1], self.suspects + (replace(first, id="suspect_4"),),
                        (first, replace(second, id=first.id), third), (second, first, third)):
            with self.subTest(ids=[row.id for row in configs]):
                self.assert_rejected("suspect_configuration",
                                     "Suspect configuration IDs do not match the narrative suspects.",
                                     suspect_configurations=configs)

    def test_invalid_configuration_objects(self):
        for value, message in [
            (None, "Suspect configurations must be a tuple."),
            (list(self.suspects), "Suspect configurations must be a tuple."),
            (({}, *self.suspects[1:]), "Invalid suspect configuration object."),
        ]:
            with self.subTest(value=value):
                self.assert_rejected("suspect_configuration", message, suspect_configurations=value)

    def test_portrait_assignment_and_compatibility(self):
        path = "suspect_configuration[suspect_1]: "
        for change, message in [
            (dict(image_id="absent"), path + "Unknown portrait ID: absent"),
            (dict(image_id=None), path + "Portrait ID must be a string."),
            (dict(image_id="female_middle_03"), "Suspect configuration portraits do not match the selected artwork."),
            (dict(gender="male"), path + "Portrait gender mismatch."),
            (dict(age_group="young"), path + "Portrait age group mismatch."),
        ]:
            with self.subTest(change=change):
                configs = (replace(self.suspects[0], **change), *self.suspects[1:])
                self.assert_rejected("suspect_configuration", message, suspect_configurations=configs)

    def test_portrait_age_types_and_boundaries(self):
        # Generation caps elderly ages at 80. Canonical compatibility extends to 120.
        for index, (low, high) in enumerate(((35, 59), (18, 34), (60, 120))):
            for age in (low, high, low - 1, high + 1, True, str(low), float(low), None):
                with self.subTest(index=index, age=age):
                    configs = list(self.suspects)
                    configs[index] = replace(configs[index], age=age)
                    self.inputs["suspect_configurations"] = tuple(configs)
                    if type(age) is int and age in (low, high):
                        self.assertEqual(self.assemble().suspects[index].age, age)
                    else:
                        self.assert_rejected("suspect_configuration",
                                             f"suspect_configuration[suspect_{index+1}]: Invalid age for portrait.")

    def test_shared_knowledge_and_related_suspects(self):
        facts = self.investigation.facts
        facts[1].known_by_suspect_ids = ["suspect_2", "suspect_1"]
        result = self.assemble()
        self.assertEqual([s.knowledge_fact_ids for s in result.suspects], [
            ["fact_002", "fact_006", "fact_012"],
            ["fact_002", "fact_007", "fact_008"],
            ["fact_009"],
        ])
        # Fact 008 concerns the pianist, but only the tenor reports it.
        self.assertIn("suspect_3", facts[7].related_suspect_ids)
        self.assertNotIn("fact_008", result.suspects[2].knowledge_fact_ids)

    def test_empty_knowledge_for_a_non_source(self):
        # Exercise an alternate attribution using the existing duet event.
        # The pianist's sole source fact is now public through the crime scene.
        fact = self.investigation.facts[8]
        fact.source_type = "timeline"
        fact.source_id = "event_003"
        fact.known_by_suspect_ids.clear()
        fact.disclosure_stage = "case_file"
        fact.public_destinations = [PublicDisclosureDestination("crime_scene", "case_file")]
        result = self.assemble()
        self.assertEqual(result.suspects[2].knowledge_fact_ids, [])
        self.assertEqual(result.suspects[1].knowledge_fact_ids, ["fact_007", "fact_008"])

    def test_evidence_coverage_and_multiple_destinations(self):
        self.investigation.facts[9].public_destinations.extend([
            PublicDisclosureDestination("evidence", "clue_3"),
            PublicDisclosureDestination("victim_background", "victim"),
        ])
        result = self.assemble()
        self.assertEqual([item.disclosed_fact_ids for item in result.evidence], [
            ["fact_001", "fact_010"], ["fact_002"], ["fact_003", "fact_010"],
            ["fact_004"], ["fact_005"],
        ])
        self.assertEqual(result.public_fact_disclosure.victim_background_fact_ids, ["fact_010"])

    def test_fd01_source_without_related_event(self):
        fact = self.investigation.facts[10]
        self.assertEqual((fact.id, fact.source_type, fact.source_id), ("fact_011", "timeline", "event_005"))
        fact.related_event_ids.clear()
        result = self.assemble()
        self.assertEqual(result.facts[10].related_event_ids, [])
        self.assertEqual(result.timeline[-1].id, "event_005")
        self.assertEqual(result.timeline[-1].related_fact_ids, ["fact_005", "fact_011"])

    def test_timeline_union_is_exact_and_ordered(self):
        self.investigation.facts[10].related_event_ids = ["event_005", "event_003", "event_004"]
        result = self.assemble()
        self.assertEqual(result.facts[10].related_event_ids, ["event_005", "event_003", "event_004"])
        self.assertEqual([event.related_fact_ids for event in result.timeline], [
            ["fact_001", "fact_010"], ["fact_002", "fact_006", "fact_007"],
            ["fact_003", "fact_008", "fact_009", "fact_011"],
            ["fact_004", "fact_011", "fact_012"], ["fact_005", "fact_011"],
        ])

    def test_all_public_sections_and_separate_evidence(self):
        facts = self.investigation.facts
        for index, section, target in [
            (0, "introduction", "case_file"), (3, "crime_scene", "case_file"),
            (9, "victim_background", "victim"), (9, "suspect_profile", "suspect_2"),
            (2, "suspect_alibi", "suspect_2"), (10, "suspect_additional_details", "suspect_3"),
        ]:
            facts[index].public_destinations.append(PublicDisclosureDestination(section, target))
        result = self.assemble()
        self.assertEqual(result.public_fact_disclosure, PublicFactDisclosure(
            ["fact_001"], ["fact_004", "fact_011"], ["fact_010"], {
                "suspect_1": SuspectFactDisclosure([], [], []),
                "suspect_2": SuspectFactDisclosure(["fact_010"], ["fact_003"], []),
                "suspect_3": SuspectFactDisclosure([], [], ["fact_011"]),
            },
        ))
        self.assertEqual(result.evidence, mystery_fixture().evidence)

    def test_reject_private_disclosures(self):
        for index in (6, 11):
            for section, target in (("evidence", "clue_1"), ("introduction", "case_file")):
                with self.subTest(index=index, section=section):
                    investigation = deepcopy(self.investigation)
                    fact = investigation.facts[index]
                    fact.public_destinations.append(PublicDisclosureDestination(section, target))
                    self.assert_rejected(
                        "draft_validation",
                        f"facts[{fact.id}].public_destinations: Non-public facts cannot have public disclosure destinations.",
                        investigation=investigation,
                    )

    def test_solution_uses_original_mapping_and_narrative(self):
        mapping = self.investigation.solution_mapping
        mapping.supporting_fact_ids.append("fact_012")
        mapping.decisive_observation_fact_ids[0].append("fact_002")
        solution = self.assemble().solution_requirements
        self.assertEqual(solution.required_fact_ids, mapping.required_fact_ids)
        self.assertEqual(solution.supporting_fact_ids, ["fact_003", "fact_005", "fact_012"])
        self.assertEqual(solution.suspect_exclusion_facts, mapping.suspect_exclusion_facts)
        self.assertEqual(solution.reasoning_chain, self.narrative.solution.reasoning_chain)
        self.assertEqual(solution.explanation, self.narrative.solution.culprit_deduction)

    def test_invalid_drafts_and_configuration_stages(self):
        self.assert_rejected("draft_validation", "narrative.title: String cannot be empty.",
                             narrative=replace(self.narrative, title=" "))
        self.assert_rejected("draft_validation", "evidence: Expected 5 items.",
                             investigation=replace(self.investigation, evidence=self.investigation.evidence[:-1]))
        self.assert_rejected("draft_validation", "narrative_configuration.year: Invalid year.",
                             configuration=replace(NARRATIVE, year=1950))
        self.assert_rejected("draft_validation", "artwork_configuration.evidence_image_ids: Expected exactly 28 evidence images.",
                             artwork=replace(ARTWORK, evidence_image_ids=()))

    def test_final_validation_failure(self):
        failure = ValidationResult(errors=["Simulated canonical rejection."])
        with patch.object(assembler, "validate_canonical_mystery", return_value=failure) as validate:
            self.assert_rejected("canonical_validation", failure.errors[0])
        validate.assert_called_once()
        self.assertIsInstance(validate.call_args.args[0], CanonicalMystery)
        self.assertEqual(validate.call_args.args[1:], (NARRATIVE, ARTWORK))

    def test_mutating_output_leaves_inputs_and_second_result_independent(self):
        before = deepcopy(self.inputs)
        first = self.assemble()
        second = self.assemble()
        pristine = deepcopy(second)
        first.suspects[0].knowledge_fact_ids.clear()
        first.timeline[1].witness_ids.clear()
        first.timeline[0].participant_ids.clear()
        first.timeline[0].related_fact_ids.clear()
        first.evidence[0].related_event_ids.clear()
        first.evidence[0].related_suspect_ids.clear()
        first.evidence[0].disclosed_fact_ids.clear()
        first.facts[0].related_event_ids.clear()
        first.facts[0].related_suspect_ids.clear()
        first.red_herrings[0].misleading_fact_ids.clear()
        first.red_herrings[0].resolving_fact_ids.clear()
        solution = first.solution_requirements
        solution.required_fact_ids.clear()
        solution.supporting_fact_ids.clear()
        solution.reasoning_chain.clear()
        solution.suspect_exclusion_facts["suspect_2"].clear()
        del solution.suspect_exclusion_facts["suspect_3"]
        disclosure = first.public_fact_disclosure
        disclosure.crime_scene_fact_ids.clear()
        disclosure.suspect_disclosures["suspect_1"].profile_fact_ids.append("fact_001")
        del disclosure.suspect_disclosures["suspect_2"]
        first.timeline.clear()
        first.facts.clear()
        self.assertEqual(self.inputs, before)
        self.assertEqual(second, pristine)
