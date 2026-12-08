import random

from dataclasses import dataclass

from ..imageCatalogue import (
    EVIDENCE_IMAGE_CATALOGUE,
    SUSPECT_IMAGE_CATALOGUE,
)


@dataclass(frozen=True)
class ArtworkConfiguration:

    evidence_image_ids: tuple[str, ...]
    suspect_image_ids: tuple[str, ...]


def generate_artwork_configuration(
    suspect_count: int,
    rng: random.Random | None = None
) -> ArtworkConfiguration:

    if rng is None:
        rng = random.Random()

    if not 3 <= suspect_count <= 5:
        raise ValueError("Invalid suspect count.")

    # Group evidence by category

    evidence_categories = {}

    for image_id in EVIDENCE_IMAGE_CATALOGUE:

        category = image_id.rsplit("_", 1)[0]

        evidence_categories.setdefault(
            category, []
        ).append(image_id)

    # Select two variants from each category

    selected_evidence = []

    for variants in evidence_categories.values():

        selected_evidence.extend(
            rng.sample(variants, 2)
        )

    rng.shuffle(selected_evidence)

    # Select the available suspect portraits

    selected_suspects = rng.sample(
        list(SUSPECT_IMAGE_CATALOGUE),
        suspect_count
    )

    return ArtworkConfiguration(
        evidence_image_ids=tuple(selected_evidence),
        suspect_image_ids=tuple(selected_suspects)
    )