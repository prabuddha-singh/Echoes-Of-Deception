
import os
import json

from dataclasses import asdict
from pathlib import Path
from random import Random

import django


os.environ.setdefault(
    "DJANGO_SETTINGS_MODULE",
    "config.settings"
)

django.setup()


from detective.generation.canonical_generator import (
    generate_canonical_mystery
)


def main():

    print("=" * 60)
    print("LIVE CANONICAL MYSTERY GENERATION")
    print("=" * 60)

    seed = 42

    print(f"Configuration seed: {seed}")
    print("Starting AI provider request...")
    print(flush=True)

    result = generate_canonical_mystery(
    rng=Random(seed),
    capture_raw_response=True
    )

    metrics = result.metrics

    # ======================================================
    # GENERATION CONFIGURATION
    # ======================================================

    print()
    print("NARRATIVE CONFIGURATION")
    print("-" * 60)

    print(result.narrative_configuration)

    print()
    print("ARTWORK CONFIGURATION")
    print("-" * 60)

    print(result.artwork_configuration)

    # ======================================================
    # GENERATION METRICS
    # ======================================================

    print()
    print("GENERATION METRICS")
    print("-" * 60)

    for key, value in asdict(metrics).items():

        if isinstance(value, float):

            print(f"{key}: {value:.4f}")

        else:

            print(f"{key}: {value}")

    # ======================================================
    # SAVE DIAGNOSTICS
    # ======================================================

    output_directory = Path(
        "canonical_generation_results"
    )

    output_directory.mkdir(
        exist_ok=True
    )
    
    if result.raw_response is not None:

     raw_response_path = (
        output_directory
        / f"raw_response_seed_{seed}.txt"
     )

     raw_response_path.write_text(
        result.raw_response,
        encoding="utf-8"
     )

     print(
        f"Raw response saved to: "
        f"{raw_response_path.resolve()}"
     )

    diagnostics = {

        "seed": seed,

        "successful": result.is_successful,

        "failure_stage": result.failure_stage,

        "errors": result.errors,

        "metrics": asdict(metrics),

        "narrative_configuration": (
            asdict(result.narrative_configuration)

            if result.narrative_configuration
            is not None

            else None
        ),

        "artwork_configuration": (
            asdict(result.artwork_configuration)

            if result.artwork_configuration
            is not None

            else None
        )
    }

    diagnostics_path = (
        output_directory
        / f"diagnostics_seed_{seed}.json"
    )

    diagnostics_path.write_text(

        json.dumps(
            diagnostics,
            indent=2,
            ensure_ascii=False
        ),

        encoding="utf-8"
    )

    # ======================================================
    # FAILURE HANDLING
    # ======================================================

    if not result.is_successful:

        print()
        print("=" * 60)
        print("GENERATION FAILED")
        print("=" * 60)

        print(
            f"Failure stage: {result.failure_stage}"
        )

        for index, error in enumerate(
            result.errors,
            start=1
        ):

            print(f"{index}. {error}")

        print()
        print(
            f"Diagnostics saved to: "
            f"{diagnostics_path.resolve()}"
        )

        raise SystemExit(1)

    # ======================================================
    # SUCCESSFUL GENERATION
    # ======================================================

    mystery = result.mystery

    print()
    print("=" * 60)
    print("GENERATION SUCCESSFUL")
    print("=" * 60)

    print(f"Title: {mystery.title}")
    print(f"Year: {mystery.crime.year}")
    print(f"Location: {mystery.crime.location}")
    print(f"Culprit: {mystery.crime.culprit_id}")

    print(f"Suspects: {len(mystery.suspects)}")
    print(f"Evidence: {len(mystery.evidence)}")
    print(f"Timeline events: {len(mystery.timeline)}")
    print(f"Canonical facts: {len(mystery.facts)}")
    print(f"Red herrings: {len(mystery.red_herrings)}")

    print(
        "Required solution facts: "
        f"{len(mystery.solution_requirements.required_fact_ids)}"
    )

    # ======================================================
    # SAVE PRIVATE CANONICAL MYSTERY
    # ======================================================

    mystery_path = (
        output_directory
        / f"canonical_mystery_seed_{seed}.json"
    )

    mystery_path.write_text(

        mystery.to_json(),

        encoding="utf-8"
    )

    print()
    print("OUTPUT FILES")
    print("-" * 60)

    print(mystery_path.resolve())
    print(diagnostics_path.resolve())


if __name__ == "__main__":

    main()
