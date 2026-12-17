"""Complete generated objects for offline endpoint tests only."""
import json
from random import Random
from types import SimpleNamespace

from .generation.artwork import generate_artwork_configuration
from .generation.suspect_configuration import generate_suspect_configurations
from .generation.mystery_prompt import Configuration
from .imageCatalogue import EVIDENCE_IMAGE_CATALOGUE


def configuration(size=3):
    rng = Random(85)
    art = generate_artwork_configuration(size, rng)
    return Configuration(art, generate_suspect_configurations(art, rng))


def complete(data, size=3):
    config = configuration(size)
    data["introduction"] = "A detective investigates a mysterious death in York in 1946."
    people = {}
    for i, p in enumerate(config.people, 1):
        if i > len(data["suspects"]):
            data["suspects"].append(dict(id=p.id, name=f"Guest {i}"))
        data["suspects"][i-1].update(
            image_id=p.image_id,
            profile="A regular visitor to the reading room who once worked for the victim "
                    "and hoped to regain a comfortable position after the recent pay dispute.",
            alibi="Claims to have spent the whole afternoon alone at home reading a novel borrowed from the library.")
        rounds = [[dict(id=f"s{i}r{r}q{n}", question=f"Interview {i}, topic {r}, detail {n}?",
                        answer=f"My recollection of {r} and {n} is uncertain.", emotion="neutral")
                   for n in range(1, 4)] for r in range(1, 4)]
        people[p.id] = dict(age=p.age, gender=p.gender, rounds=rounds,
            occupation="Clerk", personality="Guarded", relationship="Former employee",
            actual_whereabouts="Library" if i==1 else "Shop", knowledge="The victim cut pay.",
            lies="The claimed alibi is false.", concealed_information="Unpaid rent.",
            explanation="Worried about the pay dispute.",
            additional_details="The recent dispute over pay left this former employee unable to settle a mounting rent bill.")
    links = {}
    for clue, key in zip(data["clues"], config.art.evidence_image_ids):
        info = EVIDENCE_IMAGE_CATALOGUE[key]
        clue.update(image_id=key, description=info["description"], location=info["environment"])
        links[clue["id"]] = dict(event_ids=["event_001"], suspect_ids=["suspect_1"])
    timeline = [dict(id=f"event_{n:03d}", time=f"1946-05-11T15:0{n}:00", location="Library",
                     description=f"Confirmed event {n}", participant_ids=["suspect_1","victim"],
                     witness_ids=[]) for n in range(1,6)]
    data["solution"].update(year=1946, crime="Murder", motive="Pay dispute", location="Library",
        geographical_setting="York", time_of_death=timeline[-1]["time"], death_event_id="event_005",
        victim_history="Employer", actual_sequence="Private reconstruction of the argument.",
        timeline=timeline, people=people, links=links)
    return data


def approval(size=3):
    return dict(verdict="PASS", issues=[], evidence_ids=["clue_1","clue_2"],
                question_ids=[f"s{i}r{r}q1" for i in range(1,size+1) for r in range(1,4)],
                support="clue_1 and s1r1q1 support the accusation.")


def response(value):
    return SimpleNamespace(content=json.dumps(value) if isinstance(value,dict) else value,
                           response_metadata={"finish_reason":"STOP"}, usage_metadata={})
