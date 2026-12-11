
from types import SimpleNamespace
from copy import deepcopy

from detective.generation.canonical_validator import (
    validate_cross_references,
    validate_fact_sources,
    validate_fact_disclosure,
    validate_red_herrings,
    validate_solution_requirements,
    validate_crime_timestamp,
    validate_canonical_mystery
)


# ==========================================================
# BASELINE TEST OBJECT
# ==========================================================

mystery = SimpleNamespace(

    crime=SimpleNamespace(
        year=1946,
        culprit_id="suspect_2",
        time_of_death="1946-10-12T21:00:00",
        death_event_id="event_001"
    ),

    suspects=[
        SimpleNamespace(
            id="suspect_1",
            knowledge_fact_ids=[
                "fact_002",
                "fact_004"
            ]
        ),

        SimpleNamespace(
            id="suspect_2",
            knowledge_fact_ids=[
                "fact_003",
                "fact_006"
            ]
        ),

        SimpleNamespace(
            id="suspect_3",
            knowledge_fact_ids=[
                "fact_002",
                "fact_005"
            ]
        )
    ],

    timeline=[
        SimpleNamespace(
            id="event_001",
            time="1946-10-12T21:00:00",
            participant_ids=[
                "victim",
                "suspect_2"
            ],
            related_fact_ids=["fact_001", "fact_006"],
            event_type="death"
        )
    ],

    evidence=[
        SimpleNamespace(
            id="clue_1",
            related_event_ids=["event_001"],
            related_suspect_ids=["suspect_2"],
            disclosed_fact_ids=["fact_001"]
        )
    ],

    facts=[
        SimpleNamespace(
            id="fact_001",
            source_type="evidence",
            source_id="clue_1",
            disclosure_stage="case_file",
            related_event_ids=["event_001"],
            related_suspect_ids=["suspect_2"]
        ),

        SimpleNamespace(
            id="fact_002",
            source_type="suspect",
            source_id="suspect_1",
            disclosure_stage="case_file",
            related_event_ids=[],
            related_suspect_ids=["suspect_1"]
        ),

        SimpleNamespace(
            id="fact_003",
            source_type="suspect",
            source_id="suspect_2",
            disclosure_stage="interrogation",
            related_event_ids=["event_001"],
            related_suspect_ids=["suspect_2"]
        ),

        SimpleNamespace(
            id="fact_004",
            source_type="suspect",
            source_id="suspect_1",
            disclosure_stage="interrogation",
            related_event_ids=[],
            related_suspect_ids=["suspect_1"]
        ),

        SimpleNamespace(
            id="fact_005",
            source_type="suspect",
            source_id="suspect_3",
            disclosure_stage="interrogation",
            related_event_ids=[],
            related_suspect_ids=["suspect_3"]
        ),

        SimpleNamespace(
            id="fact_006",
            source_type="timeline",
            source_id="event_001",
            disclosure_stage="solution_only",
            related_event_ids=["event_001"],
            related_suspect_ids=["suspect_2"]
        )
    ],

    red_herrings=[
        SimpleNamespace(
            id="red_herring_001",
            suspect_id="suspect_1",
            misleading_fact_ids=["fact_002"],
            resolving_fact_ids=["fact_004"]
        )
    ],

    solution_requirements=SimpleNamespace(
        required_fact_ids=[
            "fact_001",
            "fact_002",
            "fact_003"
        ],

        supporting_fact_ids=[
            "fact_004",
            "fact_005"
        ],

        suspect_exclusion_facts={
            "suspect_1": ["fact_004"],
            "suspect_3": ["fact_005"]
        },

        reasoning_chain=[
            "Establish the relevant facts.",
            "Resolve the competing accounts.",
            "Identify the intended culprit."
        ]
    )
)


# ==========================================================
# TEST RUNNER
# ==========================================================

passed = 0
failed = 0


def run_test(
    name,
    validator,
    modifier=None,
    expected_error=None
):

    global passed, failed

    test_mystery = deepcopy(mystery)

    if modifier is not None:
        modifier(test_mystery)

    errors = []

    validator(test_mystery, errors)

    if expected_error is None:
        success = not errors

    else:
        success = any(
            expected_error in error
            for error in errors
        )

    if success:
        passed += 1
        print(f"PASS: {name}")

    else:
        failed += 1
        print(f"FAIL: {name}")
        print("Expected:", expected_error)
        print("Actual:", errors)


# ==========================================================
# I1.7.6 - CROSS-REFERENCES AND SOURCES
# ==========================================================

if __name__ == "__main__":
    run_test(
        "Valid cross-references",
        validate_cross_references
    )

    run_test(
        "Unknown fact reference",
        validate_cross_references,
        lambda m: m.suspects[0].knowledge_fact_ids.append(
            "fact_999"
        ),
        "Unknown reference 'fact_999'"
    )

    run_test(
        "Duplicate fact reference",
        validate_cross_references,
        lambda m: m.suspects[0].knowledge_fact_ids.append(
            "fact_002"
        ),
        "Duplicate reference 'fact_002'"
    )

    run_test(
        "Unknown event reference",
        validate_cross_references,
        lambda m: m.evidence[0].related_event_ids.append(
            "event_999"
        ),
        "Unknown reference 'event_999'"
    )

    run_test(
        "Valid fact sources",
        validate_fact_sources
    )

    run_test(
        "Invalid fact source type",
        validate_fact_sources,
        lambda m: setattr(
            m.facts[0],
            "source_type",
            "unknown"
        ),
        "Invalid source type"
    )

    run_test(
        "Incorrect fact source entity",
        validate_fact_sources,
        lambda m: setattr(
            m.facts[0],
            "source_id",
            "suspect_1"
        ),
        "Unknown evidence source"
    )

    run_test(
        "Invalid disclosure stage",
        validate_fact_sources,
        lambda m: setattr(
            m.facts[0],
            "disclosure_stage",
            "unknown"
        ),
        "Invalid disclosure stage"
    )


    # ==========================================================
    # I1.7.7 - DISCLOSURE AND KNOWLEDGE
    # ==========================================================

    run_test(
        "Valid fact disclosure",
        validate_fact_disclosure
    )

    run_test(
        "Interrogation fact without knowledgeable suspect",
        validate_fact_disclosure,
        lambda m: m.suspects[1].knowledge_fact_ids.remove(
            "fact_003"
        ),
        "Interrogation fact is not known by any suspect"
    )

    run_test(
        "Source suspect does not know attributed fact",
        validate_fact_disclosure,
        lambda m: setattr(
            m.facts[2],
            "source_id",
            "suspect_1"
        ),
        "does not know this fact"
    )

    run_test(
        "Evidence leaks private solution fact",
        validate_fact_disclosure,
        lambda m: m.evidence[0].disclosed_fact_ids.append(
            "fact_006"
        ),
        "cannot be disclosed through the public case file"
    )

    run_test(
        "Evidence leaks interrogation fact",
        validate_fact_disclosure,
        lambda m: m.evidence[0].disclosed_fact_ids.append(
            "fact_003"
        ),
        "cannot be disclosed through the public case file"
    )

    run_test(
        "Evidence has no disclosed facts",
        validate_fact_disclosure,
        lambda m: m.evidence[0].disclosed_fact_ids.clear(),
        "Evidence must disclose at least one fact"
    )

    run_test(
        "Source evidence does not disclose attributed fact",
        validate_fact_disclosure,
        lambda m: m.evidence[0].disclosed_fact_ids.clear(),
        "does not disclose this fact"
    )


    # ==========================================================
    # I1.7.8 - RED HERRINGS
    # ==========================================================

    run_test(
        "Valid red herring",
        validate_red_herrings
    )

    run_test(
        "Red herring references culprit",
        validate_red_herrings,
        lambda m: setattr(
            m.red_herrings[0],
            "suspect_id",
            "suspect_2"
        ),
        "Red herring must reference an innocent suspect"
    )

    run_test(
        "Red herring references unknown suspect",
        validate_red_herrings,
        lambda m: setattr(
            m.red_herrings[0],
            "suspect_id",
            "suspect_9"
        ),
        "Unknown suspect"
    )

    run_test(
        "Red herring without resolving facts",
        validate_red_herrings,
        lambda m: m.red_herrings[0].resolving_fact_ids.clear(),
        "At least one resolving fact is required"
    )

    run_test(
        "Red herring without misleading facts",
        validate_red_herrings,
        lambda m: m.red_herrings[0].misleading_fact_ids.clear(),
        "At least one misleading fact is required"
    )

    run_test(
        "Red herring resolution hidden until solution",
        validate_red_herrings,
        lambda m: setattr(
            m.red_herrings[0],
            "resolving_fact_ids",
            ["fact_006"]
        ),
        "is not discoverable before accusation"
    )

    run_test(
        "Overlapping misleading and resolving facts",
        validate_red_herrings,
        lambda m: setattr(
            m.red_herrings[0],
            "resolving_fact_ids",
            ["fact_002"]
        ),
        "Misleading and resolving facts overlap"
    )


    # ==========================================================
    # I1.7.9 - SOLUTION REQUIREMENTS
    # ==========================================================

    run_test(
        "Valid solution requirements",
        validate_solution_requirements
    )

    run_test(
        "Insufficient required solution facts",
        validate_solution_requirements,
        lambda m: setattr(
            m.solution_requirements,
            "required_fact_ids",
            ["fact_001"]
        ),
        "Expected between 3 and 6 unique facts"
    )

    run_test(
        "Unknown required solution fact",
        validate_solution_requirements,
        lambda m: m.solution_requirements.required_fact_ids.append(
            "fact_999"
        ),
        "Unknown reference 'fact_999'"
    )

    run_test(
        "Required fact hidden until solution",
        validate_solution_requirements,
        lambda m: m.solution_requirements.required_fact_ids.append(
            "fact_006"
        ),
        "is not discoverable before accusation"
    )

    run_test(
        "Duplicate required solution fact",
        validate_solution_requirements,
        lambda m: m.solution_requirements.required_fact_ids.append(
            "fact_001"
        ),
        "Duplicate reference 'fact_001'"
    )

    run_test(
        "Unknown supporting fact",
        validate_solution_requirements,
        lambda m: m.solution_requirements.supporting_fact_ids.append(
            "fact_999"
        ),
        "Unknown reference 'fact_999'"
    )

    run_test(
        "Overlapping required and supporting facts",
        validate_solution_requirements,
        lambda m: m.solution_requirements.supporting_fact_ids.append(
            "fact_001"
        ),
        "Required and supporting facts overlap"
    )

    run_test(
        "No required interrogation fact",
        validate_solution_requirements,
        lambda m: setattr(
            m.facts[2],
            "disclosure_stage",
            "case_file"
        ),
        "At least one required interrogation fact must exist"
    )

    run_test(
        "Missing innocent suspect exclusion",
        validate_solution_requirements,
        lambda m: m.solution_requirements.suspect_exclusion_facts.pop(
            "suspect_3"
        ),
        "Missing exclusion facts"
    )

    run_test(
        "Culprit included in exclusion mapping",
        validate_solution_requirements,
        lambda m: m.solution_requirements.suspect_exclusion_facts.update(
            {"suspect_2": ["fact_001"]}
        ),
        "Unexpected suspect identifiers"
    )

    run_test(
        "Empty suspect exclusion facts",
        validate_solution_requirements,
        lambda m: m.solution_requirements.suspect_exclusion_facts.update(
            {"suspect_1": []}
        ),
        "At least one exclusion fact is required"
    )

    run_test(
        "Hidden suspect exclusion fact",
        validate_solution_requirements,
        lambda m: m.solution_requirements.suspect_exclusion_facts.update(
            {"suspect_1": ["fact_006"]}
        ),
        "is not discoverable before accusation"
    )

    run_test(
        "Empty reasoning chain",
        validate_solution_requirements,
        lambda m: m.solution_requirements.reasoning_chain.clear(),
        "Reasoning chain cannot be empty"
    )


    # ==========================================================
    # ADDITIONAL TIMESTAMP VALIDATION
    # ==========================================================

    run_test(
        "Valid crime timestamp",
        validate_crime_timestamp
    )

    run_test(
        "Invalid crime timestamp format",
        validate_crime_timestamp,
        lambda m: setattr(
            m.crime,
            "time_of_death",
            "21:00"
        ),
        "Invalid timestamp"
    )

    run_test(
        "Crime timestamp year mismatch",
        validate_crime_timestamp,
        lambda m: setattr(
            m.crime,
            "time_of_death",
            "1947-10-12T21:00:00"
        ),
        "Timestamp year does not match crime year"
    )

    run_test(
        "Death time differs from referenced event",
        validate_crime_timestamp,
        lambda m: setattr(
            m.crime,
            "time_of_death",
            "1946-10-12T22:00:00"
        ),
        "Timestamp does not match the referenced death event"
    )


    # ==========================================================
    # MAIN VALIDATOR EARLY RETURN
    # ==========================================================

    result = validate_canonical_mystery({})

    if (
        not result.is_valid
        and result.errors == [
            "mystery: Expected CanonicalMystery."
        ]
    ):
        passed += 1
        print("PASS: Main validator rejects invalid structure")

    else:
        failed += 1
        print("FAIL: Main validator rejects invalid structure")
        print(result.errors)


    # ==========================================================
    # FINAL RESULTS
    # ==========================================================

    print()
    print("=" * 50)
    print("CANONICAL VALIDATION TEST RESULTS")
    print("=" * 50)

    print(f"Passed: {passed}")
    print(f"Failed: {failed}")
    print(f"Total:  {passed + failed}")

    if failed:
        raise SystemExit(1)

    print("ALL TESTS PASSED")
