
from dataclasses import asdict
from copy import deepcopy

from detective.generation.canonical import (
    Crime,
    TimelineEvent,
    SuspectFactDisclosure,
    PublicFactDisclosure,
    CanonicalMystery,
    CanonicalParseError,
    deserialize_value
)

from detective.generation.canonical_constraints import (
    is_valid_event_type
)


def main():

    passed = 0
    failed = 0

    def run_test(name, action, expected_error=None):

        nonlocal passed, failed

        try:
            result = action()

            success = (
                expected_error is None
                and result is True
            )

            if not success:
                print("Unexpected result:", result)

        except CanonicalParseError as error:

            success = (
                expected_error is not None
                and expected_error in str(error)
            )

            if not success:
                print("Unexpected parsing error:", error)

        except Exception as error:

            success = False

            print(
                "Unexpected exception:",
                type(error).__name__,
                str(error)
            )

        if success:
            passed += 1
            print(f"PASS: {name}")

        else:
            failed += 1
            print(f"FAIL: {name}")


    # ======================================================
    # TEST DATA
    # ======================================================

    crime_data = {
        "year": 1946,
        "geographical_setting": "London",
        "location": "Theatre",
        "culprit_id": "suspect_2",
        "motive": "Financial fraud",
        "method": "Fatal confrontation",
        "time_of_death": "1946-10-12T20:15:00",
        "actual_sequence": "The victim died in the office.",
        "death_event_id": "event_003"
    }

    timeline_data = {
        "id": "event_003",
        "time": "1946-10-12T20:15:00",
        "location": "Theatre office",
        "description": "The victim died.",
        "participant_ids": [
            "victim",
            "suspect_2"
        ],
        "witness_ids": [],
        "related_fact_ids": ["fact_001"],
        "event_type": "death"
    }

    disclosure_data = {
        "introduction_fact_ids": ["fact_001"],
        "crime_scene_fact_ids": ["fact_002"],
        "victim_background_fact_ids": ["fact_003"],

        "suspect_disclosures": {
            "suspect_1": {
                "profile_fact_ids": ["fact_004"],
                "alibi_fact_ids": ["fact_005"],
                "additional_details_fact_ids": [
                    "fact_006"
                ]
            }
        }
    }


    # ======================================================
    # HELPER FUNCTIONS
    # ======================================================

    def parse_crime(data):
        return deserialize_value(
            data,
            Crime,
            "crime"
        )

    def parse_timeline(data):
        return deserialize_value(
            data,
            TimelineEvent,
            "timeline[0]"
        )

    def parse_disclosure(data):
        return deserialize_value(
            data,
            PublicFactDisclosure,
            "public_fact_disclosure"
        )


    # ======================================================
    # VALID DESERIALIZATION
    # ======================================================

    run_test(
        "Valid crime deserialization",
        lambda: (
            parse_crime(crime_data).death_event_id
            == "event_003"
        )
    )

    run_test(
        "Valid timeline deserialization",
        lambda: (
            parse_timeline(timeline_data).event_type
            == "death"
        )
    )

    run_test(
        "Public disclosure deserialization",
        lambda: isinstance(
            parse_disclosure(disclosure_data),
            PublicFactDisclosure
        )
    )

    run_test(
        "Nested suspect disclosure type",
        lambda: isinstance(
            parse_disclosure(
                disclosure_data
            ).suspect_disclosures["suspect_1"],
            SuspectFactDisclosure
        )
    )

    run_test(
        "Public disclosure round trip",
        lambda: (
            asdict(parse_disclosure(disclosure_data))
            == disclosure_data
        )
    )


    # ======================================================
    # EVENT TYPE VALIDATION
    # ======================================================

    run_test(
        "General event type",
        lambda: is_valid_event_type("general")
    )

    run_test(
        "Death event type",
        lambda: is_valid_event_type("death")
    )

    run_test(
        "Invalid event type rejected",
        lambda: not is_valid_event_type("unknown")
    )


    # ======================================================
    # MALFORMED CRIME DATA
    # ======================================================

    missing_field_data = deepcopy(crime_data)

    del missing_field_data["death_event_id"]

    run_test(
        "Missing required field",
        lambda: parse_crime(missing_field_data),
        "Missing required fields"
    )

    unexpected_field_data = deepcopy(crime_data)

    unexpected_field_data["unknown_field"] = "invalid"

    run_test(
        "Unexpected field",
        lambda: parse_crime(unexpected_field_data),
        "Unexpected fields"
    )

    invalid_year_data = deepcopy(crime_data)

    invalid_year_data["year"] = "1946"

    run_test(
        "String used as integer",
        lambda: parse_crime(invalid_year_data),
        "crime.year: Expected int, received str"
    )

    boolean_year_data = deepcopy(crime_data)

    boolean_year_data["year"] = True

    run_test(
        "Boolean used as integer",
        lambda: parse_crime(boolean_year_data),
        "crime.year: Expected int, received bool"
    )


    # ======================================================
    # MALFORMED COLLECTIONS
    # ======================================================

    invalid_timeline_data = deepcopy(timeline_data)

    invalid_timeline_data["participant_ids"] = {}

    run_test(
        "Dictionary used as list",
        lambda: parse_timeline(invalid_timeline_data),
        "Expected list, received dict"
    )

    invalid_disclosure_data = deepcopy(disclosure_data)

    invalid_disclosure_data["suspect_disclosures"] = []

    run_test(
        "List used as dictionary",
        lambda: parse_disclosure(invalid_disclosure_data),
        "Expected dictionary, received list"
    )

    invalid_nested_data = deepcopy(disclosure_data)

    invalid_nested_data["suspect_disclosures"][
        "suspect_1"
    ] = "invalid"

    run_test(
        "Invalid nested disclosure",
        lambda: parse_disclosure(invalid_nested_data),
        "Expected object for SuspectFactDisclosure"
    )


    # ======================================================
    # JSON PARSING
    # ======================================================

    run_test(
        "Malformed JSON",
        lambda: CanonicalMystery.from_json(
            '{"title":'
        ),
        "Invalid JSON"
    )

    run_test(
        "Duplicate JSON key",
        lambda: CanonicalMystery.from_json(
            '{"title":"First","title":"Second"}'
        ),
        "Duplicate JSON key 'title'"
    )

    run_test(
        "Invalid JSON constant",
        lambda: CanonicalMystery.from_json(
            '{"year": NaN}'
        ),
        "Invalid JSON constant"
    )

    run_test(
        "Incorrect JSON input type",
        lambda: CanonicalMystery.from_json(None),
        "Expected JSON string"
    )

    run_test(
        "Invalid root collection",
        lambda: CanonicalMystery.from_json("[]"),
        "Expected object for CanonicalMystery"
    )

    run_test(
        "Missing root fields",
        lambda: CanonicalMystery.from_dict({}),
        "Missing required fields"
    )


    # ======================================================
    # FINAL RESULTS
    # ======================================================

    print()
    print("=" * 50)
    print("CANONICAL CORRECTION TEST RESULTS")
    print("=" * 50)

    print(f"Passed: {passed}")
    print(f"Failed: {failed}")
    print(f"Total:  {passed + failed}")

    if failed:
        raise SystemExit(1)

    print("ALL TESTS PASSED")


if __name__ == "__main__":
    main()
