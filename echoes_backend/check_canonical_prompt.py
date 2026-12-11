
from dataclasses import replace, fields
from pathlib import Path
from random import Random

from detective.generation.canonical import (
    CanonicalMystery,
    SuspectFactDisclosure,
    PublicFactDisclosure
)

from detective.generation.diversity import (
    generate_narrative_configuration
)

from detective.generation.artwork import (
    generate_artwork_configuration
)

from detective.generation.canonical_prompt import (
    CanonicalPromptError,
    build_schema,
    build_artwork_context,
    build_canonical_prompt
)


def main():

    passed = 0
    failed = 0

    # ======================================================
    # TEST RUNNER
    # ======================================================

    def run_test(
        name,
        action,
        expected_error=None
    ):

        nonlocal passed, failed

        try:

            result = action()

            success = (
                expected_error is None
                and result is True
            )

        except CanonicalPromptError as error:

            success = (
                expected_error is not None
                and expected_error in str(error)
            )

            if not success:
                print("Unexpected prompt error:", error)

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
    # BASELINE CONFIGURATION
    # ======================================================

    narrative = generate_narrative_configuration(
        Random(42)
    )

    artwork = generate_artwork_configuration(
        narrative.suspect_count,
        Random(42)
    )

    schema = build_schema(
        CanonicalMystery
    )

    artwork_context = build_artwork_context(
        artwork
    )

    prompt = build_canonical_prompt(
        narrative,
        artwork
    )


    # ======================================================
    # SCHEMA TESTS
    # ======================================================

    run_test(
        "Primitive string schema",
        lambda: build_schema(str) == {
            "type": "string"
        }
    )

    run_test(
        "Primitive integer schema",
        lambda: build_schema(int) == {
            "type": "integer"
        }
    )

    run_test(
        "List schema",
        lambda: build_schema(list[str]) == {
            "type": "array",
            "items": {
                "type": "string"
            }
        }
    )

    run_test(
        "Dictionary schema",
        lambda: build_schema(dict[str, int]) == {
            "type": "object",
            "additionalProperties": {
                "type": "integer"
            }
        }
    )

    run_test(
        "Canonical root object schema",
        lambda: schema["type"] == "object"
    )

    run_test(
        "All canonical fields included",
        lambda: set(schema["properties"]) == {
            field.name
            for field in fields(CanonicalMystery)
        }
    )

    run_test(
        "All canonical fields required",
        lambda: set(schema["required"]) == {
            field.name
            for field in fields(CanonicalMystery)
        }
    )

    run_test(
        "Unexpected canonical fields prohibited",
        lambda: schema["additionalProperties"] is False
    )

    run_test(
        "Death event ID included",
        lambda: (
            "death_event_id"
            in schema["properties"]["crime"]["properties"]
        )
    )

    run_test(
        "Timeline event type included",
        lambda: (
            "event_type"
            in schema["properties"]["timeline"]
                     ["items"]["properties"]
        )
    )

    run_test(
        "Public disclosure schema included",
        lambda: (
            schema["properties"]["public_fact_disclosure"]
            == build_schema(PublicFactDisclosure)
        )
    )

    run_test(
        "Nested suspect disclosure schema",
        lambda: (
            schema["properties"]["public_fact_disclosure"]
                  ["properties"]["suspect_disclosures"]
                  ["additionalProperties"]

            == build_schema(SuspectFactDisclosure)
        )
    )

    run_test(
        "Unsupported schema type rejected",
        lambda: build_schema(set[str]),
        "Unsupported schema type"
    )


    # ======================================================
    # ARTWORK CONTEXT TESTS
    # ======================================================

    run_test(
        "Exactly 28 evidence candidates",
        lambda: len(
            artwork_context["available_evidence_images"]
        ) == 28
    )

    run_test(
        "Exact selected evidence membership",
        lambda: set(
            artwork_context["available_evidence_images"]
        ) == set(
            artwork.evidence_image_ids
        )
    )

    run_test(
        "Correct portrait count",
        lambda: len(
            artwork_context["required_suspect_portraits"]
        ) == narrative.suspect_count
    )

    run_test(
        "Exact selected portrait membership",
        lambda: set(
            artwork_context["required_suspect_portraits"]
        ) == set(
            artwork.suspect_image_ids
        )
    )


    # ======================================================
    # PROMPT CONTENT TESTS
    # ======================================================

    run_test(
        "Prompt generated successfully",
        lambda: isinstance(prompt, str) and bool(prompt)
    )

    run_test(
        "Configured year included",
        lambda: f'"year": {narrative.year}' in prompt
    )

    run_test(
        "Configured setting included",
        lambda: narrative.setting in prompt
    )

    run_test(
        "Configured motive included",
        lambda: narrative.motive in prompt
    )

    run_test(
        "Investigation structure included",
        lambda: narrative.investigation_structure in prompt
    )

    run_test(
        "Configured culprit included",
        lambda: (
            f'"culprit_id": "{narrative.culprit_id}"'
            in prompt
        )
    )

    run_test(
        "All selected evidence IDs included",
        lambda: all(
            image_id in prompt
            for image_id in artwork.evidence_image_ids
        )
    )

    run_test(
        "All selected portraits included",
        lambda: all(
            image_id in prompt
            for image_id in artwork.suspect_image_ids
        )
    )

    run_test(
        "Disclosure instructions included",
        lambda: (
            "INFORMATION DISCLOSURE RULES"
            in prompt
        )
    )

    run_test(
        "Solution instructions included",
        lambda: (
            "LOGICAL SOLVABILITY REQUIREMENTS"
            in prompt
        )
    )

    run_test(
        "JSON schema included",
        lambda: (
            "REQUIRED JSON SCHEMA"
            in prompt
        )
    )

    run_test(
        "Deterministic prompt generation",
        lambda: (
            build_canonical_prompt(narrative, artwork)
            == prompt
        )
    )


    # ======================================================
    # INVALID CONFIGURATION TESTS
    # ======================================================

    run_test(
        "Invalid narrative rejected",
        lambda: build_canonical_prompt(

            replace(
                narrative,
                year=2026
            ),

            artwork
        ),
        "Invalid year"
    )

    run_test(
        "Invalid artwork pool rejected",
        lambda: build_canonical_prompt(

            narrative,

            replace(
                artwork,
                evidence_image_ids=(
                    artwork.evidence_image_ids[:-1]
                )
            )
        ),
        "Expected exactly 28 evidence images"
    )


    # ======================================================
    # EXPORT PROMPT FOR MANUAL INSPECTION
    # ======================================================

    output_path = Path(
        "canonical_prompt_preview.txt"
    )

    output_path.write_text(
        prompt,
        encoding="utf-8"
    )


    # ======================================================
    # FINAL REPORT
    # ======================================================

    print()

    print("=" * 50)

    print("CANONICAL PROMPT TEST RESULTS")

    print("=" * 50)

    print(f"Passed: {passed}")

    print(f"Failed: {failed}")

    print(f"Total:  {passed + failed}")

    print()

    print("PROMPT STATISTICS")

    print(f"Characters: {len(prompt)}")

    print(f"Words: {len(prompt.split())}")

    print(f"UTF-8 bytes: {len(prompt.encode('utf-8'))}")

    print()

    print("NARRATIVE CONFIGURATION")

    print(narrative)

    print()

    print("PROMPT PREVIEW FILE")

    print(output_path.resolve())

    if failed:

        raise SystemExit(1)

    print()

    print("ALL TESTS PASSED")


if __name__ == "__main__":

    main()
