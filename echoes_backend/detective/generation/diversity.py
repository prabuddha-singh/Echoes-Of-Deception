import random
from dataclasses import dataclass


YEARS = tuple(range(1940, 1950))


SETTINGS = (
    "Theatre",
    "Railway station",
    "Hotel",
    "Country estate",
    "Newspaper office",
    "Hospital",
    "University",
    "Private residence",
    "Art gallery",
    "Restaurant",
    "Industrial factory",
    "Library",
    "Auction house",
    "Private members club",
    "Boarding house",
    "Warehouse",
    "Law office",
    "Publishing house",
    "Radio station",
    "Antique shop",
)


MOTIVES = (
    "Professional rivalry",
    "Financial betrayal",
    "Personal revenge",
    "Blackmail",
    "Concealment of fraud",
    "Inheritance dispute",
    "Romantic betrayal",
    "Fear of public exposure",
    "Political conflict",
    "Family conflict",
    "Destruction of reputation",
    "Disputed ownership",
    "Broken agreement",
    "Concealment of a past crime",
    "Resentment over exploitation",
)


INVESTIGATION_STRUCTURES = (
    "Contradictory alibis",
    "Misleading physical evidence",
    "Conflicting witness statements",
    "Concealed relationships",
    "Disputed timeline",
    "Misleading ownership of evidence",
    "False assumptions about motive",
    "Hidden financial connections",
    "Conflicting accounts of access",
    "Deliberately misleading testimony",
)

@dataclass(frozen=True)
class NarrativeConfiguration:

    year: int
    setting: str
    motive: str
    investigation_structure: str

    suspect_count: int
    culprit_id: str

def generate_narrative_configuration(
    rng: random.Random | None = None
) -> NarrativeConfiguration:

    if rng is None:
        rng = random.Random()

    suspect_count = rng.randint(3, 5)

    culprit_index = rng.randint(1, suspect_count)

    return NarrativeConfiguration(
        year=rng.choice(YEARS),

        setting=rng.choice(SETTINGS),

        motive=rng.choice(MOTIVES),

        investigation_structure=rng.choice(
            INVESTIGATION_STRUCTURES
        ),

        suspect_count=suspect_count,

        culprit_id=f"suspect_{culprit_index}"
    )