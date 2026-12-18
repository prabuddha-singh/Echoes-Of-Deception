
from random import Random
from pathlib import Path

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


rng = Random(42)

configuration = (
    generate_narrative_configuration(rng)
)

artwork = generate_artwork_configuration(
    configuration.suspect_count,
    rng
)

suspects = generate_suspect_configurations(
    artwork,
    rng
)

prompt = build_narrative_prompt(

    configuration,

    artwork,

    suspects
)


print("=" * 60)
print("NARRATIVE PROMPT VERIFICATION")
print("=" * 60)

print(configuration)

print()

for suspect in suspects:

    print(suspect)

print()
print(f"Prompt characters: {len(prompt)}")
print(f"Prompt words: {len(prompt.split())}")
print(
    f"Prompt UTF-8 bytes: "
    f"{len(prompt.encode('utf-8'))}"
)


assert "NARRATIVE FOUNDATION GENERATION" in prompt

assert "FIXED SUSPECT DEMOGRAPHICS" in prompt

assert "HISTORICAL ACCURACY" in prompt

assert "LOGICAL SOLUTION REQUIREMENTS" in prompt

assert "REQUIRED JSON SCHEMA" in prompt

assert configuration.culprit_id in prompt

assert '"year":1940' in prompt

assert '"suspect_count":5' in prompt

assert '"knowledge_fact_ids"' not in prompt

assert '"disclosed_fact_ids"' not in prompt

assert '"public_fact_disclosure"' not in prompt


second_prompt = build_narrative_prompt(

    configuration,

    artwork,

    suspects
)

assert prompt == second_prompt


output_directory = Path(
    "canonical_generation_results"
)

output_directory.mkdir(exist_ok=True)

output_path = (
    output_directory
    / "narrative_prompt_preview.txt"
)

output_path.write_text(
    prompt,
    encoding="utf-8"
)

print()
print("12/12 prompt checks passed.")
print(f"Prompt saved to: {output_path.resolve()}")
