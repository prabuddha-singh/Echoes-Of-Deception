"""Exercise the public validator with one fresh private case per mutation."""
from copy import deepcopy
from dataclasses import replace
from unittest import TestCase

from .canonical_test_fixture import ARTWORK, NARRATIVE, mystery_fixture
from .generation.canonical_validator import (
    validate_artwork_configuration_integrity, validate_canonical_mystery,
    validate_entity_counts, validate_narrative_configuration_integrity,
)


def errors(mystery):
    return validate_canonical_mystery(mystery, NARRATIVE, ARTWORK).errors


def set_field(mystery, path, value):
    parts = path.split(".")
    target = mystery
    for part in parts[:-1]:
        target = target[int(part)] if part.isdigit() else getattr(target, part)
    setattr(target, parts[-1], value)


class CanonicalValidationTests(TestCase):
    def check_cases(self, cases):
        for path, value, message in cases:
            with self.subTest(path=path, value=value):
                mystery = mystery_fixture()
                set_field(mystery, path, value)
                self.assertIn(message, errors(mystery))

    def test_full_fixture_and_optional_configurations(self):
        for narrative in (NARRATIVE, None):
            for artwork in (ARTWORK, None):
                result = validate_canonical_mystery(mystery_fixture(), narrative, artwork)
                self.assertTrue(result.is_valid, result.errors)
                self.assertEqual(result.errors, [])

    def test_structural_errors_stop_deeper_checks(self):
        for path, value, message in [
            ("crime.year", True, "mystery.crime.year: Expected int, received bool."),
            ("title", " \t", "mystery.title: String cannot be empty."),
            ("victim", {}, "mystery.victim: Expected Victim."),
            ("suspects", None, "mystery.suspects: Expected list."),
            ("timeline.0.participant_ids", [{}], "mystery.timeline[0].participant_ids[0]: Expected str, received dict."),
            ("solution_requirements.suspect_exclusion_facts", [], "mystery.solution_requirements.suspect_exclusion_facts: Expected dictionary."),
            ("solution_requirements.suspect_exclusion_facts", {2: []}, "mystery.solution_requirements.suspect_exclusion_facts.key: Expected str, received int."),
        ]:
            with self.subTest(path=path):
                mystery = mystery_fixture()
                mystery.crime.culprit_id = "absent"
                set_field(mystery, path, value)
                self.assertEqual(errors(mystery), [message])
        mystery = mystery_fixture()
        del mystery.victim.name
        self.assertEqual(errors(mystery), ["mystery.victim.name: Missing field."])
        self.assertEqual(errors(None), ["mystery: Expected CanonicalMystery."])

    def test_count_boundaries(self):
        for field, low, high in (("suspects", 3, 5), ("evidence", 5, 5), ("timeline", 5, 12),
                                 ("facts", 12, 25), ("red_herrings", 1, 3)):
            for size in (low-1, low, high, high+1):
                with self.subTest(field=field, size=size):
                    mystery = mystery_fixture()
                    rows = getattr(mystery, field)
                    setattr(mystery, field, [deepcopy(rows[i % len(rows)]) for i in range(size)])
                    messages = []
                    validate_entity_counts(mystery, messages)
                    if low <= size <= high:
                        self.assertEqual(messages, [])
                    else:
                        message = f"{field}: Expected between {low} and {high} entities, received {size}."
                        self.assertEqual(messages, [message])
                        self.assertIn(message, errors(mystery))

    def test_identifiers_in_each_collection(self):
        for field in ("suspects", "timeline", "evidence", "facts", "red_herrings"):
            mystery = mystery_fixture()
            rows = getattr(mystery, field)
            original = rows[0].id
            rows.append(deepcopy(rows[0]))
            self.assertIn(f"{field}[{len(rows)-1}]: Duplicate identifier '{original}'.", errors(mystery))
            rows.pop()
            rows[0].id += "x"
            self.assertIn(f"{field}[0]: Invalid identifier '{original}x'.", errors(mystery))

    def test_narrative_rules(self):
        self.check_cases([
            ("crime.year", 1950, "crime.year: Year must be between 1940 and 1949."),
            ("suspects.2.id", "suspect_4", "suspects: Suspect identifiers must be consecutive starting from suspect_1."),
            ("crime.culprit_id", "missing", "crime.culprit_id: Culprit must reference an existing suspect."),
            *(("victim.age", n, "victim.age: Invalid victim age.") for n in (0, 121)),
            *(("suspects.0.age", n, "suspect_1.age: Invalid suspect age.") for n in (17, 121)),
        ])

    def test_selected_narrative(self):
        for changes, message in [
            (dict(year=1947), "crime.year: Expected 1947, received 1946."),
            (dict(suspect_count=4), "suspects: Configuration requires 4 suspects, received 3."),
            (dict(culprit_id="suspect_2"), "crime.culprit_id: Expected suspect_2, received suspect_1."),
        ]:
            with self.subTest(changes=changes):
                self.assertEqual(validate_canonical_mystery(mystery_fixture(), replace(NARRATIVE, **changes)).errors, [message])

    def test_catalogue_uniqueness_and_pool(self):
        self.check_cases([
            ("evidence.0.image_id", "absent", "clue_1.image_id: Unknown evidence image 'absent'."),
            ("suspects.0.image_id", "absent", "suspect_1.image_id: Unknown suspect image 'absent'."),
            ("evidence.1.image_id", "letter_01", "clue_2.image_id: Duplicate evidence image 'letter_01'."),
            ("suspects.1.image_id", "female_middle_04", "suspect_2.image_id: Duplicate suspect image 'female_middle_04'."),
            ("evidence.0.image_id", "letter_03", "clue_1.image_id: Image 'letter_03' is not in the selected evidence pool."),
        ])
        mystery = mystery_fixture()
        mystery.suspects[0].image_id = "female_middle_03"
        self.assertCountEqual(errors(mystery), ["Missing selected suspect images: ['female_middle_04'].",
                                               "Unexpected suspect images: ['female_middle_03']."])
        self.assertEqual(validate_canonical_mystery(mystery).errors, [])

    def test_portrait_compatibility(self):
        self.check_cases([("suspects.0.gender", "male", "suspect_1.image_id: Portrait gender does not match suspect gender.")])
        for index, group, low, high in ((0, "middle", 35, 59), (1, "young", 18, 34), (2, "old", 60, 120)):
            for age in (low-1, low, high, high+1):
                mystery = mystery_fixture()
                suspect = mystery.suspects[index]
                suspect.age = age
                if low <= age <= high:
                    self.assertEqual(errors(mystery), [])
                else:
                    self.assertIn(f"{suspect.id}.image_id: Age {age} is incompatible with portrait group '{group}'.", errors(mystery))

    def test_timeline(self):
        for value in ("1946-5-18T19:30:00", "1946-02-30T19:30:00", "1946-05-18T19:30:00Z"):
            self.check_cases([("timeline.0.time", value, f"event_001.time: Invalid timestamp '{value}'. Expected YYYY-MM-DDTHH:MM:SS."),
                              ("crime.time_of_death", value, f"crime.time_of_death: Invalid timestamp '{value}'. Expected YYYY-MM-DDTHH:MM:SS.")])
        self.check_cases([
            ("timeline.1.time", "1946-05-18T18:00:00", "event_002.time: Timeline events must be chronologically ordered."),
            ("crime.time_of_death", "1947-05-18T20:05:00", "crime.time_of_death: Timestamp year does not match crime year."),
            ("timeline.3.participant_ids", ["suspect_1"], "crime.death_event_id: Victim must participate in the death event."),
        ])
        mystery = mystery_fixture()
        mystery.timeline[1].time = mystery.timeline[0].time
        self.assertEqual(errors(mystery), [])

    def test_reference_lists(self):
        for collection, field, owner, valid in [
            ("timeline", "participant_ids", "event_001", "victim"),
            ("timeline", "witness_ids", "event_001", "suspect_2"),
            ("timeline", "related_fact_ids", "event_001", "fact_001"),
            ("suspects", "knowledge_fact_ids", "suspect_1", "fact_006"),
            ("evidence", "disclosed_fact_ids", "clue_1", "fact_001"),
            ("evidence", "related_event_ids", "clue_1", "event_001"),
            ("evidence", "related_suspect_ids", "clue_1", "suspect_1"),
            ("facts", "related_event_ids", "fact_001", "event_001"),
            ("facts", "related_suspect_ids", "fact_001", "suspect_1"),
        ]:
            noun = "character" if field in ("participant_ids", "witness_ids") else "reference"
            self.check_cases([(f"{collection}.0.{field}", ["missing"], f"{owner}.{field}: Unknown {noun} 'missing'."),
                              (f"{collection}.0.{field}", [valid, valid], f"{owner}.{field}: Duplicate {noun} '{valid}'.")])

    def test_sources_and_stages(self):
        self.check_cases([
            ("facts.0.source_type", "rumour", "fact_001.source_type: Invalid source type 'rumour'."),
            ("facts.0.disclosure_stage", "later", "fact_001.disclosure_stage: Invalid disclosure stage 'later'."),
        ])
        for index, source in ((0, "evidence"), (5, "suspect"), (9, "victim"), (10, "timeline")):
            self.check_cases([(f"facts.{index}.source_id", "missing",
                               f"fact_{index+1:03}.source_id: Unknown {source} source 'missing'.")])

    def test_disclosure_and_knowledge(self):
        self.check_cases([
            ("suspects.1.knowledge_fact_ids", ["fact_008"], "fact_007: Interrogation fact is not known by any suspect."),
            ("facts.6.source_id", "suspect_1", "fact_007: Source suspect 'suspect_1' does not know this fact."),
            ("evidence.0.disclosed_fact_ids", ["fact_010"], "fact_001: Source evidence 'clue_1' does not disclose this fact."),
            ("evidence.0.disclosed_fact_ids", [], "clue_1.disclosed_fact_ids: Evidence must disclose at least one fact."),
            *(("evidence.0.disclosed_fact_ids", [key], f"clue_1.disclosed_fact_ids: Fact '{key}' cannot be disclosed through the public case file.")
              for key in ("fact_012", "fact_007")),
        ])

    def test_red_herring(self):
        path = "red_herring_001"
        self.check_cases([
            ("red_herrings.0.suspect_id", "absent", path+".suspect_id: Unknown suspect."),
            ("red_herrings.0.suspect_id", "suspect_1", path+".suspect_id: Red herring must reference an innocent suspect."),
            ("red_herrings.0.resolving_fact_ids", ["fact_010"], path+": Misleading and resolving facts overlap: ['fact_010']."),
        ])
        for role in ("misleading", "resolving"):
            field = f"{role}_fact_ids"
            self.check_cases([(f"red_herrings.0.{field}", value, f"{path}.{field}: {msg}") for value, msg in [
                ([], f"At least one {role} fact is required."),
                (["fact_012"], "Fact 'fact_012' is not discoverable before accusation."),
                (["missing"], "Unknown reference 'missing'."),
            ]])

    def test_required_fact_boundaries_and_interrogation(self):
        field = "solution_requirements.required_fact_ids"
        required = mystery_fixture().solution_requirements.required_fact_ids
        for n in (2, 7):
            self.check_cases([(field, (required + ["fact_006"])[:n], f"{field}: Expected between 3 and 6 unique facts, received {n}.")])
        for ids in (required[:2] + ["fact_007"], required):
            mystery = mystery_fixture()
            mystery.solution_requirements.required_fact_ids = ids
            self.assertEqual(errors(mystery), [])
        self.check_cases([
            (field, required+["fact_001"], field+": Duplicate reference 'fact_001'."),
            (field, required[:-1]+["missing"], field+": Unknown reference 'missing'."),
            (field, required[:-1]+["fact_012"], field+": Fact 'fact_012' is not discoverable before accusation."),
            (field, required[:3], field+": At least one required interrogation fact must exist."),
        ])

    def test_supporting_and_exclusions(self):
        prefix = "solution_requirements."
        mapping = prefix+"suspect_exclusion_facts"
        base = mystery_fixture().solution_requirements.suspect_exclusion_facts
        self.check_cases([
            (prefix+"supporting_fact_ids", ["missing"], prefix+"supporting_fact_ids: Unknown reference 'missing'."),
            (prefix+"supporting_fact_ids", ["fact_001"], "solution_requirements: Required and supporting facts overlap: ['fact_001']."),
            (mapping, {"suspect_2": base["suspect_2"]}, mapping+": Missing exclusion facts for ['suspect_3']."),
            (mapping, dict(base, suspect_1=["fact_001"]), mapping+": Unexpected suspect identifiers ['suspect_1']."),
            (prefix+"reasoning_chain", [], prefix+"reasoning_chain: Reasoning chain cannot be empty."),
            *((mapping, dict(base, suspect_2=value), mapping+"[suspect_2]: "+message) for value, message in [
                ([], "At least one exclusion fact is required."), (["missing"], "Unknown reference 'missing'."),
                (["fact_012"], "Fact 'fact_012' is not discoverable before accusation."),
            ]),
        ])


class CurrentPolicyTests(TestCase):
    """Characterizations to revisit when the corresponding policies change."""
    def test_hidden_supporting_fact(self):
        mystery = mystery_fixture()
        mystery.solution_requirements.supporting_fact_ids = ["fact_012"]
        self.assertEqual(errors(mystery), [])

    def test_metadata_only_required_and_exclusion_fact(self):
        mystery = mystery_fixture()
        # The victim's debt claim loses its only evidence disclosure.
        mystery.evidence[0].disclosed_fact_ids.remove("fact_010")
        mystery.solution_requirements.required_fact_ids[0] = "fact_010"
        mystery.solution_requirements.suspect_exclusion_facts["suspect_2"] = ["fact_010"]
        self.assertEqual(errors(mystery), ["fact_010: Case-file fact has no public disclosure route."])

    def test_unrelated_event_at_death_time(self):
        mystery = mystery_fixture()
        mystery.timeline[3].description = "The auditor is alive and reads a programme alone."
        self.assertEqual(errors(mystery), [])

    def test_timeline_source_requires_reverse_link(self):
        mystery = mystery_fixture()
        mystery.timeline[-1].related_fact_ids.remove("fact_011")
        self.assertEqual(errors(mystery), [
            "fact_011: Source timeline event 'event_005' does not reference this fact."
        ])

    def test_valid_configuration_terms_can_differ_from_story(self):
        config = replace(NARRATIVE, setting="Warehouse", motive="Family conflict")
        self.assertEqual(validate_canonical_mystery(mystery_fixture(), config).errors, [])


class DeathEventTests(TestCase):
    def test_death_identity_and_classification(self):
        for path, value, diagnostic in [
            ("timeline.3.event_type", "general", "timeline: Expected exactly one death event, received 0."),
            ("timeline.0.event_type", "death", "timeline: Expected exactly one death event, received 2."),
            ("timeline.0.event_type", "birth", "event_001.event_type: Invalid event type 'birth'."),
            ("crime.death_event_id", "event_999", "crime.death_event_id: Expected exactly one matching timeline event."),
            ("timeline.0.id", "event_004", "crime.death_event_id: Expected exactly one matching timeline event."),
            ("crime.death_event_id", "event_001", "crime.death_event_id: Referenced event must have event_type 'death'."),
            ("crime.time_of_death", "1946-05-18T20:04:00", "crime.time_of_death: Timestamp does not match the referenced death event."),
        ]:
            with self.subTest(path=path, value=value):
                mystery = mystery_fixture()
                set_field(mystery, path, value)
                self.assertIn(diagnostic, errors(mystery))


class ConfigurationIntegrityTests(TestCase):
    def test_narrative_integrity_at_both_entry_points(self):
        for config, diagnostic in [
            (NARRATIVE, None),
            ({}, "narrative_configuration: Expected NarrativeConfiguration."),
            *((replace(NARRATIVE, **{field: value}), f"narrative_configuration.{field}: {message}.")
              for field, value, message in [
                  ("year", 1950, "Invalid year"), ("setting", "Moon", "Invalid setting"),
                  ("motive", "unknown", "Invalid motive"), ("investigation_structure", "absent", "Invalid investigation structure"),
                  ("suspect_count", 2, "Invalid suspect count"), ("suspect_count", 6, "Invalid suspect count"),
                  ("culprit_id", "suspect_4", "Invalid culprit assignment"),
                  ("suspect_count", True, "Expected int, received bool"), ("setting", [], "Expected str, received list"),
              ]),
        ]:
            with self.subTest(config=config):
                messages = []
                self.assertEqual(validate_narrative_configuration_integrity(config, messages), diagnostic is None)
                self.assertEqual(messages, [diagnostic] if diagnostic else [])
                self.assertEqual(validate_canonical_mystery(mystery_fixture(), config, ARTWORK).errors, messages)

    def test_artwork_integrity_at_both_entry_points(self):
        evidence, portraits = ARTWORK.evidence_image_ids, ARTWORK.suspect_image_ids
        unbalanced = tuple("letter_03" if key == "key_02" else key for key in evidence)
        self.assertEqual(len(set(unbalanced)), 28)
        for field, value, message in [
            ("evidence_image_ids", None, "Expected tuple."),
            ("suspect_image_ids", list(portraits), "Expected tuple."),
            ("evidence_image_ids", ([],) + evidence[1:], "Expected str, received list."),
            ("suspect_image_ids", (False,) + portraits[1:], "Expected str, received bool."),
            ("evidence_image_ids", evidence[:-1], "Expected exactly 28 evidence images."),
            ("evidence_image_ids", ("missing",) + evidence[1:], "Unknown evidence image 'missing'."),
            ("evidence_image_ids", evidence[1:2] + evidence[1:], "Duplicate evidence image IDs."),
            ("evidence_image_ids", unbalanced, "Category 'key' must contain exactly 2 images, received 1."),
            ("suspect_image_ids", portraits[:2], "Invalid portrait count."),
            ("suspect_image_ids", portraits + ("female_middle_03",), "Expected 3 portraits, received 4."),
            ("suspect_image_ids", portraits[1:2] + portraits[1:], "Duplicate suspect image IDs."),
            ("suspect_image_ids", ("missing",) + portraits[1:], "Unknown suspect image 'missing'."),
        ]:
            with self.subTest(field=field, message=message):
                config = replace(ARTWORK, **{field: value})
                messages = []
                self.assertFalse(validate_artwork_configuration_integrity(config, 3, messages))
                path = f"artwork_configuration.{field}"
                if message.startswith("Expected str"):
                    path += "[0]"
                self.assertIn(f"{path}: {message}", messages)
                self.assertEqual(validate_canonical_mystery(mystery_fixture(), NARRATIVE, config).errors, messages)
        for config, expected in [(ARTWORK, []), ({}, ["artwork_configuration: Expected ArtworkConfiguration."])]:
            messages = []
            self.assertEqual(validate_artwork_configuration_integrity(config, 3, messages), not expected)
            self.assertEqual(messages, expected)
            self.assertEqual(validate_canonical_mystery(mystery_fixture(), NARRATIVE, config).errors, expected)


class PublicDisclosureTests(TestCase):
    def test_single_delivery_route_through_each_public_section(self):
        for field in ("introduction_fact_ids", "crime_scene_fact_ids", "victim_background_fact_ids",
                      "profile_fact_ids", "alibi_fact_ids", "additional_details_fact_ids"):
            with self.subTest(field=field):
                mystery = mystery_fixture()
                mapping = mystery.public_fact_disclosure
                mapping.crime_scene_fact_ids.clear()
                owner = mapping if hasattr(mapping, field) else mapping.suspect_disclosures["suspect_3"]
                getattr(owner, field).append("fact_011")
                self.assertEqual(errors(mystery), [])
                # Repetition across sections (including evidence) is legal.
                mapping.victim_background_fact_ids.append("fact_001")
                self.assertEqual(errors(mystery), [])

    def test_unmapped_public_fact_in_each_role(self):
        for role in ("optional", "required", "exclusion", "red_herring"):
            with self.subTest(role=role):
                mystery = mystery_fixture()
                solution = mystery.solution_requirements
                if role == "required":
                    solution.required_fact_ids[0] = "fact_011"
                elif role == "exclusion":
                    solution.suspect_exclusion_facts["suspect_3"] = ["fact_011"]
                elif role == "red_herring":
                    mystery.red_herrings[0].resolving_fact_ids = ["fact_011"]
                mystery.public_fact_disclosure.crime_scene_fact_ids.clear()
                self.assertEqual(errors(mystery), ["fact_011: Case-file fact has no public disclosure route."])

    def test_invalid_section_contents(self):
        for fact_ids, diagnostic in [
            (["unknown"], "Unknown reference 'unknown'."),
            (["fact_010", "fact_010"], "Duplicate reference 'fact_010'."),
            (["fact_007"], "Fact 'fact_007' cannot be disclosed through the public case file."),
            (["fact_012"], "Fact 'fact_012' cannot be disclosed through the public case file."),
        ]:
            for field in ("introduction_fact_ids", "profile_fact_ids"):
                with self.subTest(fact_ids=fact_ids, field=field):
                    mystery = mystery_fixture()
                    owner = mystery.public_fact_disclosure
                    path = "public_fact_disclosure"
                    if field == "profile_fact_ids":
                        owner = owner.suspect_disclosures["suspect_2"]
                        path += ".suspect_disclosures[suspect_2]"
                    setattr(owner, field, fact_ids)
                    self.assertEqual(errors(mystery), [f"{path}.{field}: {diagnostic}"])

    def test_suspect_mapping_keys(self):
        mystery = mystery_fixture()
        mapping = mystery.public_fact_disclosure.suspect_disclosures
        mapping["suspect_4"] = mapping.pop("suspect_1")
        self.assertCountEqual(errors(mystery), [
            "public_fact_disclosure.suspect_disclosures: Missing suspect disclosure mappings for ['suspect_1'].",
            "public_fact_disclosure.suspect_disclosures: Unknown suspect disclosure mappings for ['suspect_4'].",
        ])
