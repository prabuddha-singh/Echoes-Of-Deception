
import os
import json

from pathlib import Path
from random import Random
from datetime import datetime, timezone
from dataclasses import asdict
from time import perf_counter

os.environ.setdefault(
    "DJANGO_SETTINGS_MODULE",
    "config.settings"
)

import django

django.setup()

from detective.ai_provider import (
    get_provider_name,
    create_llm
)

from detective.generation.diversity import (
    generate_narrative_configuration
)

from detective.generation.artwork import (
    generate_artwork_configuration
)

from detective.generation.suspect_configuration import (
    generate_suspect_configurations
)

from detective.generation.narrative_prompt import (
    build_narrative_prompt
)

from detective.generation.narrative_draft import (
    NarrativeDraft
)

from detective.generation.narrative_draft_validator import (
    validate_narrative_draft
)

from detective.generation.staged_generator import (
    generate_draft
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

    / "narrative_only"

    / f"seed_{SEED}_{timestamp}"
)

output_directory.mkdir(
    parents=True,
    exist_ok=False
)


# ==========================================================
# EXPORT HELPERS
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


def save_text(filename, content):

    path = output_directory / filename

    path.write_text(
        content,
        encoding="utf-8"
    )


# ==========================================================
# GENERATE FIXED CONFIGURATIONS
# ==========================================================

total_start = perf_counter()

configuration = generate_narrative_configuration(
    rng
)

artwork = generate_artwork_configuration(

    configuration.suspect_count,
    rng
)

suspects = generate_suspect_configurations(

    artwork,
    rng
)


# ==========================================================
# INITIALIZE PROVIDER
# ==========================================================

provider = get_provider_name()

print("=" * 65)
print("INDEPENDENT NARRATIVE GENERATION")
print("=" * 65)

print(f"Provider: {provider}")
print(f"Configuration seed: {SEED}")

print()
print(configuration)

print()

for suspect in suspects:

    print(suspect)


initialization_start = perf_counter()

llm = create_llm(provider)

initialization_seconds = (
    perf_counter() - initialization_start
)


# ==========================================================
# TRACK PROVIDER INVOCATIONS
# ==========================================================

invocation_count = 0


def record_invocation():

    global invocation_count

    invocation_count += 1


# ==========================================================
# BUILD AND PRESERVE EXACT PROMPT
# ==========================================================

def build_prompt():

    prompt = build_narrative_prompt(

        configuration,

        artwork,

        suspects
    )

    save_text(
        "narrative_prompt.txt",
        prompt
    )

    return prompt


# ==========================================================
# EXECUTE ONLY NARRATIVE GENERATION
# ==========================================================

print()
print("Starting narrative generation...", flush=True)

result = generate_draft(

    llm=llm,

    provider=provider,

    stage_name="narrative",

    prompt_builder=build_prompt,

    parser=NarrativeDraft.from_json,

    validator=lambda draft: validate_narrative_draft(

        draft,

        configuration
    ),

    on_invocation=record_invocation,

    capture_raw_response=True
)

total_seconds = (
    perf_counter() - total_start
)


# ==========================================================
# DISPLAY RESULTS
# ==========================================================

metrics = result.metrics

print()
print("=" * 65)
print("NARRATIVE GENERATION RESULT")
print("=" * 65)

print(f"Successful: {result.is_successful}")

print(f"Failure stage: {result.failure_stage}")

print(f"Provider invocations: {invocation_count}")

print(f"Errors: {len(result.errors)}")

print()

for index, error in enumerate(
    result.errors,
    start=1
):

    print(f"{index}. {error}")


# ==========================================================
# DISPLAY METRICS
# ==========================================================

print()
print("=" * 65)
print("GENERATION METRICS")
print("=" * 65)

print(f"Prompt characters: {metrics.prompt_characters}")

print(f"Prompt words: {metrics.prompt_words}")

print(f"Response characters: {metrics.response_characters}")

print(f"Input tokens: {metrics.input_tokens}")

print(f"Output tokens: {metrics.output_tokens}")

print(f"Reasoning tokens: {metrics.reasoning_tokens}")

print(f"Total tokens: {metrics.total_tokens}")

print(f"Finish reason: {metrics.finish_reason}")

print(
    f"Provider initialization: "
    f"{initialization_seconds:.4f}s"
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
    f"Total execution time: "
    f"{total_seconds:.4f}s"
)


# ==========================================================
# EXPORT DIAGNOSTICS
# ==========================================================

diagnostics = {

    "benchmark_type": "narrative_only",

    "seed": SEED,

    "timestamp_utc": timestamp,

    "successful": result.is_successful,

    "failure_stage": result.failure_stage,

    "errors": result.errors,

    "provider": provider,

    "provider_invocations": invocation_count,

    "provider_initialization_seconds": (
        initialization_seconds
    ),

    "total_seconds": total_seconds,

    "metrics": asdict(metrics),

    "narrative_configuration": asdict(
        configuration
    ),

    "artwork_configuration": asdict(
        artwork
    ),

    "suspect_configurations": [

        asdict(suspect)

        for suspect in suspects
    ]
}

save_json(
    "diagnostics.json",
    diagnostics
)


# ==========================================================
# PRESERVE RAW RESPONSE
# ==========================================================

if result.raw_response is not None:

    save_text(

        "narrative_raw_response.txt",

        result.raw_response
    )


# ==========================================================
# PRESERVE STRUCTURALLY ACCEPTED NARRATIVE
# ==========================================================

if result.is_successful:

    narrative = result.draft

    save_json(

        "narrative_draft.json",

        narrative.to_dict()
    )

    print()
    print("=" * 65)
    print("STRUCTURALLY ACCEPTED NARRATIVE")
    print("=" * 65)

    print(f"Title: {narrative.title}")

    print(f"Suspects: {len(narrative.suspects)}")

    print(f"Timeline events: {len(narrative.timeline)}")

    print(
        "Decisive observations: "
        f"{len(narrative.solution.decisive_observations)}"
    )

    print(
        "Innocent exclusions: "
        f"{len(narrative.solution.innocent_suspect_exclusions)}"
    )

    print()
    print("Semantic evaluation remains pending.")


# ==========================================================
# COMPLETION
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
