
import os
import json

from pathlib import Path
from random import Random
from datetime import datetime, timezone
from dataclasses import asdict

os.environ.setdefault(
    "DJANGO_SETTINGS_MODULE",
    "config.settings"
)

import django

django.setup()

from detective.generation.staged_generator import (
    generate_staged_canonical_mystery
)


# ==========================================================
# BENCHMARK CONFIGURATION
# ==========================================================

SEED = 42

rng = Random(SEED)

timestamp = datetime.now(
    timezone.utc
).strftime("%Y%m%d_%H%M%S_%f")

output_directory = (

    Path("canonical_generation_results")

    / "staged"

    / f"seed_{SEED}_{timestamp}"
)

output_directory.mkdir(
    parents=True,
    exist_ok=False
)


# ==========================================================
# FILE EXPORT HELPERS
# ==========================================================

def save_json(filename, data):

    path = output_directory / filename

    path.write_text(

        json.dumps(

            data,

            indent=2,

            ensure_ascii=False,

            allow_nan=False
        ),

        encoding="utf-8"
    )

    return path


def save_text(filename, content):

    path = output_directory / filename

    path.write_text(

        content,

        encoding="utf-8"
    )

    return path


# ==========================================================
# METRICS DISPLAY
# ==========================================================

def display_metric(label, value):

    if value is None:

        value = "Unavailable"

    print(f"{label}: {value}")


def display_stage_metrics(name, metrics):

    print()
    print("=" * 65)
    print(name.upper())
    print("=" * 65)

    if metrics is None:

        print("Stage was not reached.")

        return

    display_metric(

        "Provider",

        metrics.provider
    )

    display_metric(

        "Provider invoked",

        metrics.provider_invoked
    )

    display_metric(

        "Prompt characters",

        metrics.prompt_characters
    )

    display_metric(

        "Prompt words",

        metrics.prompt_words
    )

    display_metric(

        "Response characters",

        metrics.response_characters
    )

    display_metric(

        "Input tokens",

        metrics.input_tokens
    )

    display_metric(

        "Output tokens",

        metrics.output_tokens
    )

    display_metric(

        "Total tokens",

        metrics.total_tokens
    )

    display_metric(

        "Reasoning tokens",

        metrics.reasoning_tokens
    )

    display_metric(

        "Finish reason",

        metrics.finish_reason
    )

    print(
        f"Prompt construction: "
        f"{metrics.prompt_seconds:.4f}s"
    )

    print(
        f"Provider latency: "
        f"{metrics.provider_seconds:.4f}s"
    )

    print(
        f"Parsing time: "
        f"{metrics.parsing_seconds:.4f}s"
    )

    print(
        f"Validation time: "
        f"{metrics.validation_seconds:.4f}s"
    )

    print(
        f"Total stage time: "
        f"{metrics.total_seconds:.4f}s"
    )


# ==========================================================
# EXECUTE LIVE GENERATION
# ==========================================================

print("=" * 65)
print("LIVE STAGED CANONICAL GENERATION")
print("=" * 65)

print(f"Configuration seed: {SEED}")

print(f"Output directory: {output_directory}")

print()
print("Starting live generation...", flush=True)


result = generate_staged_canonical_mystery(

    rng=rng,

    capture_raw_response=True
)


# ==========================================================
# DISPLAY CONFIGURATIONS
# ==========================================================

print()
print("=" * 65)
print("GENERATION CONFIGURATION")
print("=" * 65)

print(result.narrative_configuration)

if result.suspect_configurations is not None:

    print()

    for suspect in result.suspect_configurations:

        print(suspect)


# ==========================================================
# DISPLAY STAGE METRICS
# ==========================================================

display_stage_metrics(

    "Narrative generation",

    result.metrics.narrative
)

display_stage_metrics(

    "Investigation generation",

    result.metrics.investigation
)


# ==========================================================
# DISPLAY AGGREGATE METRICS
# ==========================================================

print()
print("=" * 65)
print("AGGREGATE GENERATION METRICS")
print("=" * 65)

metrics = result.metrics

display_metric(

    "Provider",

    metrics.provider
)

display_metric(

    "Provider invocations",

    metrics.provider_invocations
)

display_metric(

    "Combined input tokens",

    metrics.input_tokens
)

display_metric(

    "Combined output tokens",

    metrics.output_tokens
)

display_metric(

    "Combined total tokens",

    metrics.total_tokens
)

display_metric(

    "Combined reasoning tokens",

    metrics.reasoning_tokens
)

print(
    f"Configuration time: "
    f"{metrics.configuration_seconds:.4f}s"
)

print(
    f"Provider initialization: "
    f"{metrics.provider_initialization_seconds:.4f}s"
)

print(
    f"Combined provider latency: "
    f"{metrics.provider_seconds:.4f}s"
)

print(
    f"Assembly time: "
    f"{metrics.assembly_seconds:.4f}s"
)

print(
    f"Total generation time: "
    f"{metrics.total_seconds:.4f}s"
)


# ==========================================================
# DISPLAY GENERATION RESULT
# ==========================================================

print()
print("=" * 65)
print("GENERATION RESULT")
print("=" * 65)

print(
    f"Successful: "
    f"{result.is_successful}"
)

print(
    f"Failure stage: "
    f"{result.failure_stage}"
)

print(
    f"Validation/error count: "
    f"{len(result.errors)}"
)

if result.errors:

    print()

    for index, error in enumerate(
        result.errors,
        start=1
    ):

        print(f"{index}. {error}")


if result.mystery is not None:

    mystery = result.mystery

    print()
    print(f"Title: {mystery.title}")
    print(f"Culprit: {mystery.crime.culprit_id}")
    print(f"Suspects: {len(mystery.suspects)}")
    print(f"Evidence: {len(mystery.evidence)}")
    print(f"Facts: {len(mystery.facts)}")
    print(f"Timeline events: {len(mystery.timeline)}")
    print(f"Red herrings: {len(mystery.red_herrings)}")


# ==========================================================
# EXPORT DIAGNOSTICS
# ==========================================================

diagnostics = {

    "seed": SEED,

    "timestamp_utc": timestamp,

    "successful": result.is_successful,

    "failure_stage": result.failure_stage,

    "errors": result.errors,

    "metrics": result.metrics.to_dict(),

    "narrative_configuration": (

        asdict(result.narrative_configuration)

        if result.narrative_configuration is not None

        else None
    ),

    "artwork_configuration": (

        asdict(result.artwork_configuration)

        if result.artwork_configuration is not None

        else None
    ),

    "suspect_configurations": (

        [
            asdict(suspect)

            for suspect in result.suspect_configurations
        ]

        if result.suspect_configurations is not None

        else None
    )
}

save_json(

    "diagnostics.json",

    diagnostics
)


# ==========================================================
# EXPORT PRIVATE INTERMEDIATE DRAFTS
# ==========================================================

if result.narrative_draft is not None:

    save_json(

        "narrative_draft.json",

        result.narrative_draft.to_dict()
    )


if result.investigation_draft is not None:

    save_json(

        "investigation_draft.json",

        result.investigation_draft.to_dict()
    )


# ==========================================================
# EXPORT RAW AI RESPONSES
# ==========================================================

if result.narrative_raw_response is not None:

    save_text(

        "narrative_raw_response.txt",

        result.narrative_raw_response
    )


if result.investigation_raw_response is not None:

    save_text(

        "investigation_raw_response.txt",

        result.investigation_raw_response
    )


# ==========================================================
# EXPORT FINAL CANONICAL MYSTERY
# ==========================================================

if result.mystery is not None:

    save_json(

        "canonical_mystery.json",

        result.mystery.to_dict()
    )


# ==========================================================
# COMPLETE
# ==========================================================

print()
print("=" * 65)
print("BENCHMARK FILES")
print("=" * 65)

for path in sorted(output_directory.iterdir()):

    print(
        f"{path.name}: "
        f"{path.stat().st_size} bytes"
    )

print()
print(f"Saved to: {output_directory.resolve()}")
