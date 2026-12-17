
from dataclasses import dataclass
from random import Random

from .artwork import ArtworkConfiguration

from ..imageCatalogue import (
    SUSPECT_IMAGE_CATALOGUE
)


# ==========================================================
# AGE GROUP CONSTRAINTS
# ==========================================================

AGE_GROUP_RANGES = {

    "young": (18, 34),

    "middle": (35, 59),

    "old": (60, 120)
}


class SuspectConfigurationError(ValueError):

    pass


# ==========================================================
# INDIVIDUAL SUSPECT CONFIGURATION
# ==========================================================

@dataclass(frozen=True)
class SuspectConfiguration:

    id: str

    image_id: str

    gender: str

    age: int

    age_group: str


# ==========================================================
# PORTRAIT METADATA EXTRACTION
# ==========================================================

def get_portrait_demographics(
    image_id: str
) -> tuple[str, str]:

    if not isinstance(image_id, str):

        raise SuspectConfigurationError(
            "Portrait ID must be a string."
        )

    if image_id not in SUSPECT_IMAGE_CATALOGUE:

        raise SuspectConfigurationError(
            f"Unknown portrait ID: {image_id}"
        )

    parts = image_id.split("_")

    if len(parts) != 3:

        raise SuspectConfigurationError(
            f"Invalid portrait ID format: {image_id}"
        )

    gender, age_group, variant = parts

    if gender not in {"male", "female"}:

        raise SuspectConfigurationError(
            f"Invalid portrait gender: {gender}"
        )

    if age_group not in AGE_GROUP_RANGES:

        raise SuspectConfigurationError(
            f"Invalid age group: {age_group}"
        )

    if not variant.isdigit():

        raise SuspectConfigurationError(
            f"Invalid portrait variant: {variant}"
        )

    return gender, age_group


# ==========================================================
# GENERATE SUSPECT CONFIGURATIONS
# ==========================================================

def generate_suspect_configurations(

    artwork: ArtworkConfiguration,

    rng: Random | None = None

) -> tuple[SuspectConfiguration, ...]:

    if not isinstance(
        artwork,
        ArtworkConfiguration
    ):

        raise SuspectConfigurationError(
            "Invalid artwork configuration."
        )

    if rng is None:

        rng = Random()

    portrait_ids = artwork.suspect_image_ids

    if not isinstance(portrait_ids, tuple):

        raise SuspectConfigurationError(
            "Portrait IDs must be a tuple."
        )

    if not 3 <= len(portrait_ids) <= 5:

        raise SuspectConfigurationError(
            "Expected between 3 and 5 portraits."
        )

    if any(
        not isinstance(image_id, str)
        for image_id in portrait_ids
    ):

        raise SuspectConfigurationError(
            "Every portrait ID must be a string."
        )

    if len(set(portrait_ids)) != len(portrait_ids):

        raise SuspectConfigurationError(
            "Duplicate suspect portraits are not allowed."
        )

    configurations = []

    for index, image_id in enumerate(
        portrait_ids,
        start=1
    ):

        gender, age_group = (
            get_portrait_demographics(
                image_id
            )
        )

        minimum_age, maximum_age = (
            AGE_GROUP_RANGES[age_group]
        )

        # Avoid unusually elderly characters by default.
        # The canonical validator still permits ages up to 120.

        if age_group == "old":

            maximum_age = 80

        age = rng.randint(
            minimum_age,
            maximum_age
        )

        configuration = SuspectConfiguration(

            id=f"suspect_{index}",

            image_id=image_id,

            gender=gender,

            age=age,

            age_group=age_group
        )

        configurations.append(
            configuration
        )

    return tuple(configurations)
