
from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace
from random import Random

from detective.generation.canonical import (
    PublicFactDisclosure,
    SuspectFactDisclosure
)

from detective.generation.diversity import (
    generate_narrative_configuration
)

from detective.generation.artwork import (
    generate_artwork_configuration
)

from detective.generation.canonical_validator import (
    validate_narrative_configuration_integrity,
    validate_artwork_configuration_integrity,
    validate_crime_timestamp,
    validate_public_fact_disclosure,
    validate_timeline_fact_reciprocity
)


def main():

    passed = 0
    failed = 0

    # ======================================================
    # TEST RUNNER
    # ======================================================

    def run_test(
        name,
        validator,
        args,
        expected_error=None
    ):

        nonlocal passed, failed

        errors = []

        try:

            validator(*args, errors)

            if expected_error is None:

                success = not errors

            else:

                success = any(
                    expected_error in error
                    for error in errors
                )

        except Exception as error:

            success = False

            errors.append(
                f"Unexpected exception: "
                f"{type(error).__name__}: {error}"
            )

        if success:

            passed += 1

            print(f"PASS: {name}")

        else:

            failed += 1

            print(f"FAIL: {name}")

            print("Expected:", expected_error)

            print("Actual:", errors)


    # ======================================================
    # NARRATIVE CONFIGURATION TESTS
    # ======================================================

    narrative = generate_narrative_configuration(
        Random(42)
    )

    run_test(
        "Valid narrative configuration",
        validate_narrative_configuration_integrity,
        (narrative,)
    )

    run_test(
        "Incorrect narrative object type",
        validate_narrative_configuration_integrity,
        ({},),
        "Expected NarrativeConfiguration"
    )

    run_test(
        "Invalid narrative year",
        validate_narrative_configuration_integrity,
        (replace(narrative, year=2026),),
        "Invalid year"
    )

    run_test(
        "Invalid narrative setting",
        validate_narrative_configuration_integrity,
        (
            replace(
                narrative,
                setting="Unknown setting"
            ),
        ),
        "Invalid setting"
    )

    run_test(
        "Invalid narrative motive",
        validate_narrative_configuration_integrity,
        (
            replace(
                narrative,
                motive="Unknown motive"
            ),
        ),
        "Invalid motive"
    )

    run_test(
        "Invalid investigation structure",
        validate_narrative_configuration_integrity,
        (
            replace(
                narrative,
                investigation_structure="Unknown"
            ),
        ),
        "Invalid investigation structure"
    )

    run_test(
        "Invalid narrative suspect count",
        validate_narrative_configuration_integrity,
        (
            replace(
                narrative,
                suspect_count=10
            ),
        ),
        "Invalid suspect count"
    )

    run_test(
        "Invalid narrative culprit assignment",
        validate_narrative_configuration_integrity,
        (
            replace(
                narrative,
                culprit_id="suspect_99"
            ),
        ),
        "Invalid culprit assignment"
    )

    run_test(
        "Boolean used as narrative year",
        validate_narrative_configuration_integrity,
        (
            replace(
                narrative,
                year=True
            ),
        ),
        "Expected int, received bool"
    )


    # ======================================================
    # ARTWORK CONFIGURATION TESTS
    # ======================================================

    artwork = generate_artwork_configuration(
        3,
        Random(42)
    )

    run_test(
        "Valid artwork configuration",
        validate_artwork_configuration_integrity,
        (artwork, 3)
    )

    run_test(
        "Invalid artwork object type",
        validate_artwork_configuration_integrity,
        ({}, 3),
        "Expected ArtworkConfiguration"
    )

    run_test(
        "Incorrect artwork collection type",
        validate_artwork_configuration_integrity,
        (
            replace(
                artwork,
                evidence_image_ids=None
            ),
            3
        ),
        "Expected tuple"
    )

    run_test(
        "Incorrect evidence pool size",
        validate_artwork_configuration_integrity,
        (
            replace(
                artwork,
                evidence_image_ids=(
                    artwork.evidence_image_ids[:-1]
                )
            ),
            3
        ),
        "Expected exactly 28 evidence images"
    )

    run_test(
        "Duplicate evidence pool image",
        validate_artwork_configuration_integrity,
        (
            replace(
                artwork,
                evidence_image_ids=(
                    artwork.evidence_image_ids[:-1]
                    + (artwork.evidence_image_ids[0],)
                )
            ),
            3
        ),
        "Duplicate evidence image IDs"
    )

    run_test(
        "Unknown evidence pool image",
        validate_artwork_configuration_integrity,
        (
            replace(
                artwork,
                evidence_image_ids=(
                    artwork.evidence_image_ids[:-1]
                    + ("unknown_image",)
                )
            ),
            3
        ),
        "Unknown evidence image"
    )

    # Construct 28 distinct images but uneven categories.
    from detective.imageCatalogue import (
        EVIDENCE_IMAGE_CATALOGUE
    )

    modified_pool = list(
        artwork.evidence_image_ids
    )

    removed_category = (
        modified_pool[0].rsplit("_", 1)[0]
    )

    replacement_image = next(

        image_id

        for image_id in EVIDENCE_IMAGE_CATALOGUE

        if image_id not in modified_pool

        and image_id.rsplit("_", 1)[0]
        != removed_category
    )

    modified_pool[0] = replacement_image

    run_test(
        "Incorrect evidence category distribution",
        validate_artwork_configuration_integrity,
        (
            replace(
                artwork,
                evidence_image_ids=tuple(modified_pool)
            ),
            3
        ),
        "must contain exactly 2 images"
    )

    run_test(
        "Incorrect portrait count",
        validate_artwork_configuration_integrity,
        (
            replace(
                artwork,
                suspect_image_ids=(
                    artwork.suspect_image_ids[:-1]
                )
            ),
            3
        ),
        "Expected 3 portraits"
    )

    run_test(
        "Duplicate selected portrait",
        validate_artwork_configuration_integrity,
        (
            replace(
                artwork,
                suspect_image_ids=(
                    artwork.suspect_image_ids[:-1]
                    + (artwork.suspect_image_ids[0],)
                )
            ),
            3
        ),
        "Duplicate suspect image IDs"
    )

    run_test(
        "Unknown suspect portrait",
        validate_artwork_configuration_integrity,
        (
            replace(
                artwork,
                suspect_image_ids=(
                    artwork.suspect_image_ids[:-1]
                    + ("unknown_portrait",)
                )
            ),
            3
        ),
        "Unknown suspect image"
    )


    # ======================================================
    # DEATH EVENT TEST FIXTURE
    # ======================================================

    death_mystery = SimpleNamespace(

        crime=SimpleNamespace(
            year=1946,
            time_of_death="1946-10-12T20:15:00",
            death_event_id="event_002"
        ),

        timeline=[

            SimpleNamespace(
                id="event_001",
                time="1946-10-12T19:30:00",
                event_type="general",
                participant_ids=["suspect_1"]
            ),

            SimpleNamespace(
                id="event_002",
                time="1946-10-12T20:15:00",
                event_type="death",
                participant_ids=[
                    "victim",
                    "suspect_2"
                ]
            )
        ]
    )


    def run_mutation_test(
        name,
        validator,
        baseline,
        modifier,
        expected_error
    ):

        test_object = deepcopy(baseline)

        modifier(test_object)

        run_test(
            name,
            validator,
            (test_object,),
            expected_error
        )


    # ======================================================
    # DEATH EVENT TESTS
    # ======================================================

    run_test(
        "Valid death event",
        validate_crime_timestamp,
        (death_mystery,)
    )

    run_mutation_test(
        "No death event",
        validate_crime_timestamp,
        death_mystery,
        lambda m: setattr(
            m.timeline[1],
            "event_type",
            "general"
        ),
        "Expected exactly one death event"
    )

    run_mutation_test(
        "Multiple death events",
        validate_crime_timestamp,
        death_mystery,
        lambda m: setattr(
            m.timeline[0],
            "event_type",
            "death"
        ),
        "Expected exactly one death event"
    )

    run_mutation_test(
        "Invalid timeline event type",
        validate_crime_timestamp,
        death_mystery,
        lambda m: setattr(
            m.timeline[0],
            "event_type",
            "unknown"
        ),
        "Invalid event type"
    )

    run_mutation_test(
        "Unknown death event reference",
        validate_crime_timestamp,
        death_mystery,
        lambda m: setattr(
            m.crime,
            "death_event_id",
            "event_999"
        ),
        "Expected exactly one matching timeline event"
    )

    run_mutation_test(
        "Death references general event",
        validate_crime_timestamp,
        death_mystery,
        lambda m: setattr(
            m.crime,
            "death_event_id",
            "event_001"
        ),
        "must have event_type 'death'"
    )

    run_mutation_test(
        "Death timestamp mismatch",
        validate_crime_timestamp,
        death_mystery,
        lambda m: setattr(
            m.crime,
            "time_of_death",
            "1946-10-12T22:00:00"
        ),
        "does not match the referenced death event"
    )

    run_mutation_test(
        "Victim missing from death event",
        validate_crime_timestamp,
        death_mystery,
        lambda m: m.timeline[1].participant_ids.remove(
            "victim"
        ),
        "Victim must participate in the death event"
    )

    run_mutation_test(
        "Death year mismatch",
        validate_crime_timestamp,
        death_mystery,
        lambda m: setattr(
            m.crime,
            "year",
            1947
        ),
        "Timestamp year does not match crime year"
    )


    # ======================================================
    # PUBLIC DISCLOSURE FIXTURE
    # ======================================================

    disclosure_mystery = SimpleNamespace(

        suspects=[

            SimpleNamespace(
                id="suspect_1"
            ),

            SimpleNamespace(
                id="suspect_2"
            )
        ],

        facts=[

            SimpleNamespace(
                id="fact_001",
                disclosure_stage="case_file"
            ),

            SimpleNamespace(
                id="fact_002",
                disclosure_stage="case_file"
            ),

            SimpleNamespace(
                id="fact_003",
                disclosure_stage="case_file"
            ),

            SimpleNamespace(
                id="fact_004",
                disclosure_stage="interrogation"
            ),

            SimpleNamespace(
                id="fact_005",
                disclosure_stage="solution_only"
            )
        ],

        evidence=[

            SimpleNamespace(
                id="clue_1",
                disclosed_fact_ids=["fact_003"]
            )
        ],

        public_fact_disclosure=PublicFactDisclosure(

            introduction_fact_ids=["fact_001"],

            crime_scene_fact_ids=[],

            victim_background_fact_ids=[],

            suspect_disclosures={

                "suspect_1": SuspectFactDisclosure(
                    profile_fact_ids=["fact_002"],
                    alibi_fact_ids=[],
                    additional_details_fact_ids=[]
                ),

                "suspect_2": SuspectFactDisclosure(
                    profile_fact_ids=[],
                    alibi_fact_ids=[],
                    additional_details_fact_ids=[]
                )
            }
        )
    )


    # ======================================================
    # PUBLIC DISCLOSURE TESTS
    # ======================================================

    run_test(
        "Valid public disclosure mappings",
        validate_public_fact_disclosure,
        (disclosure_mystery,)
    )

    run_mutation_test(
        "Public fact without delivery route",
        validate_public_fact_disclosure,
        disclosure_mystery,
        lambda m: (
            m.public_fact_disclosure
            .introduction_fact_ids.clear()
        ),
        "Case-file fact has no public disclosure route"
    )

    run_mutation_test(
        "Evidence fact without delivery route",
        validate_public_fact_disclosure,
        disclosure_mystery,
        lambda m: (
            m.evidence[0].disclosed_fact_ids.clear()
        ),
        "Case-file fact has no public disclosure route"
    )

    run_mutation_test(
        "Interrogation fact leaks into public section",
        validate_public_fact_disclosure,
        disclosure_mystery,
        lambda m: (
            m.public_fact_disclosure
            .introduction_fact_ids.append("fact_004")
        ),
        "cannot be disclosed through the public case file"
    )

    run_mutation_test(
        "Private fact leaks into public section",
        validate_public_fact_disclosure,
        disclosure_mystery,
        lambda m: (
            m.public_fact_disclosure
            .introduction_fact_ids.append("fact_005")
        ),
        "cannot be disclosed through the public case file"
    )

    run_mutation_test(
        "Unknown public fact reference",
        validate_public_fact_disclosure,
        disclosure_mystery,
        lambda m: (
            m.public_fact_disclosure
            .crime_scene_fact_ids.append("fact_999")
        ),
        "Unknown reference 'fact_999'"
    )

    run_mutation_test(
        "Duplicate public section reference",
        validate_public_fact_disclosure,
        disclosure_mystery,
        lambda m: (
            m.public_fact_disclosure
            .introduction_fact_ids.append("fact_001")
        ),
        "Duplicate reference 'fact_001'"
    )

    run_mutation_test(
        "Missing suspect disclosure mapping",
        validate_public_fact_disclosure,
        disclosure_mystery,
        lambda m: (
            m.public_fact_disclosure
            .suspect_disclosures.pop("suspect_2")
        ),
        "Missing suspect disclosure mappings"
    )

    run_mutation_test(
        "Unknown suspect disclosure mapping",
        validate_public_fact_disclosure,
        disclosure_mystery,
        lambda m: (
            m.public_fact_disclosure
            .suspect_disclosures.update({

                "suspect_99": SuspectFactDisclosure(
                    profile_fact_ids=[],
                    alibi_fact_ids=[],
                    additional_details_fact_ids=[]
                )
            })
        ),
        "Unknown suspect disclosure mappings"
    )

    repeated_disclosure = deepcopy(
        disclosure_mystery
    )

    repeated_disclosure.public_fact_disclosure\
        .crime_scene_fact_ids.append("fact_001")

    run_test(
        "Fact repeated across different public sections",
        validate_public_fact_disclosure,
        (repeated_disclosure,)
    )


    # ======================================================
    # TIMELINE RECIPROCITY TESTS
    # ======================================================

    reciprocal_mystery = SimpleNamespace(

        timeline=[

            SimpleNamespace(
                id="event_001",
                related_fact_ids=["fact_001"]
            )
        ],

        facts=[

            SimpleNamespace(
                id="fact_001",
                source_type="timeline",
                source_id="event_001"
            )
        ]
    )

    run_test(
        "Valid reciprocal timeline relationship",
        validate_timeline_fact_reciprocity,
        (reciprocal_mystery,)
    )

    run_mutation_test(
        "Missing reciprocal timeline fact",
        validate_timeline_fact_reciprocity,
        reciprocal_mystery,
        lambda m: (
            m.timeline[0].related_fact_ids.clear()
        ),
        "does not reference this fact"
    )


    # ======================================================
    # FINAL RESULTS
    # ======================================================

    print()

    print("=" * 50)

    print("VALIDATOR CORRECTION TEST RESULTS")

    print("=" * 50)

    print(f"Passed: {passed}")

    print(f"Failed: {failed}")

    print(f"Total:  {passed + failed}")

    if failed:

        raise SystemExit(1)

    print("ALL TESTS PASSED")


if __name__ == "__main__":

    main()
