
from random import Random

from detective.generation.diversity import (
    generate_narrative_configuration
)

from detective.generation.artwork import (
    generate_artwork_configuration
)

from detective.generation.suspect_configuration import (
    generate_suspect_configurations,
    get_portrait_demographics,
    AGE_GROUP_RANGES
)


rng = Random(42)

narrative = (
    generate_narrative_configuration(rng)
)

artwork = generate_artwork_configuration(
    narrative.suspect_count,
    rng
)

configurations = generate_suspect_configurations(
    artwork,
    rng
)


print("=" * 60)
print("DETERMINISTIC SUSPECT CONFIGURATION")
print("=" * 60)

print(f"Culprit: {narrative.culprit_id}")
print(f"Suspect count: {narrative.suspect_count}")
print()


for configuration in configurations:

    print(
        f"{configuration.id}: "
        f"{configuration.image_id} | "
        f"{configuration.gender} | "
        f"Age: {configuration.age} | "
        f"{configuration.age_group}"
    )


print()
print("Running configuration checks...")


total_checked = 0


for seed in range(1000):

    rng = Random(seed)

    narrative = (
        generate_narrative_configuration(rng)
    )

    artwork = generate_artwork_configuration(
        narrative.suspect_count,
        rng
    )

    configurations = (
        generate_suspect_configurations(
            artwork,
            rng
        )
    )

    assert len(configurations) == (
        narrative.suspect_count
    )

    assert tuple(
        c.image_id for c in configurations
    ) == artwork.suspect_image_ids

    assert len({
        c.id for c in configurations
    }) == len(configurations)

    assert len({
        c.image_id for c in configurations
    }) == len(configurations)

    assert narrative.culprit_id in {
        c.id for c in configurations
    }

    for index, configuration in enumerate(
        configurations,
        start=1
    ):

        assert configuration.id == (
            f"suspect_{index}"
        )

        assert type(configuration.age) is int

        gender, age_group = (
            get_portrait_demographics(
                configuration.image_id
            )
        )

        assert configuration.gender == gender

        assert configuration.age_group == age_group

        minimum, maximum = (
            AGE_GROUP_RANGES[age_group]
        )

        assert minimum <= configuration.age <= maximum

        total_checked += 1


print()
print("1000/1000 configuration seeds passed.")
print(f"Total suspect configurations checked: {total_checked}")
print("All demographic constraints satisfied.")
