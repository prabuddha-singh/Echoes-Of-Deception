"""Private canonical regression fixture. Never use its full serialization as public case data."""
from .generation.artwork import ArtworkConfiguration
from .generation.canonical import (
    CanonicalFact, CanonicalMystery, Crime, Evidence, RedHerring,
    PublicFactDisclosure, SolutionRequirements, Suspect, SuspectFactDisclosure, TimelineEvent, Victim,
)
from .generation.diversity import NarrativeConfiguration
from .imageCatalogue import EVIDENCE_IMAGE_CATALOGUE

NARRATIVE = NarrativeConfiguration(1946, "Theatre", "Concealment of fraud",
                                   "Contradictory alibis", 3, "suspect_1")
ARTWORK = ArtworkConfiguration(
    tuple(key for key in EVIDENCE_IMAGE_CATALOGUE if key.endswith(("_01", "_02"))),
    ("female_middle_04", "male_young_01", "male_old_02"),
)


def mystery_fixture():
    manager, tenor, pianist = ARTWORK.suspect_image_ids
    s1, s2, s3 = "suspect_1", "suspect_2", "suspect_3"
    e1, e2, e3, e4, e5 = [f"event_{n:03}" for n in range(1, 6)]
    f = [None] + [f"fact_{n:03}" for n in range(1, 13)]
    office = "Gallery office"
    stage = "Auditorium stage"
    date = "1946-05-18T"
    death = date + "20:05:00"
    suspects = [
        Suspect(s1, "Iris Bell", 45, "female", "Theatre manager", manager,
                "Runs the theatre accounts.", "Reported box-office receipts to the auditor.",
                "Collected the office key.", "Disputed the auditor’s totals.",
                "I watched the duet from the wings.", "Met the auditor in the gallery office.",
                "Diverted receipts from the Saturday concerts.", [f[6], f[12]]),
        Suspect(s2, "Luc Morel", 28, "male", "Tenor", tenor,
                "Sings in the resident company.", "Owed the auditor a rehearsal fee.",
                "Performed a continuous duet.", "Argued over the fee that afternoon.",
                "I sang the entire duet on stage.", "Sang beside the pianist.",
                "Pawned his watch to pay the fee.", [f[7], f[8]]),
        Suspect(s3, "Noël Hart", 66, "male", "Pianist", pianist,
                "Accompanies the resident company.", "Rented a room from the auditor.",
                "Played the evening duet.", "Objected to a rent increase.",
                "I accompanied Luc throughout the duet.", "Played in view of the audience.",
                "Planned to move out after closing night.", [f[9]]),
    ]
    timeline = [
        TimelineEvent(e1, date+"19:30:00", office, "The auditor seals his report and summons Iris.",
                      ["victim"], [], [f[1], f[10]], event_type="general"),
        TimelineEvent(e2, date+"19:55:00", "Wings", "Iris signs for the gallery key and climbs the stairs.",
                      [s1], [s2], [f[2], f[6], f[7]], event_type="general"),
        TimelineEvent(e3, date+"20:00:00", stage, "Luc and Noël begin the ten-minute duet.",
                      [s2, s3], [], [f[3], f[8], f[9]], event_type="general"),
        TimelineEvent(e4, death, office, "The auditor falls during a struggle with Iris and dies.",
                      ["victim", s1], [], [f[4], f[12]], event_type="death"),
        TimelineEvent(e5, date+"20:12:00", office, "The pianist finds the auditor beside the broken tumbler.",
                      [s3], [], [f[5], f[11]], event_type="general"),
    ]
    def clue(n, name, image, location, origin, significance, event, people):
        return Evidence(f"clue_{n}", name, image, location, EVIDENCE_IMAGE_CATALOGUE[image]["description"],
                        origin, significance, [event], people, [f[n]])

    evidence = [
        clue(1, "Sealed audit report", "letter_01", office, "Auditor’s outgoing post",
             "Records missing receipts under the manager’s sole control.", e1, [s1]),
        clue(2, "Gallery key", "key_01", "Wings", "Evening key register",
             "Its numbered tag matches the checkout recorded for Iris.", e2, [s1]),
        clue(3, "Print on the programme", "fingerprint_01", stage, "Tenor’s marked score",
             "Identifies the score Luc used for the duet.", e3, [s2, s3]),
        clue(4, "Cracked watch", "pocket_watch_02", office, "Found under the auditor",
             "The stopped dial corroborates the time of the fall.", e4, [s1]),
        clue(5, "Broken tumbler", "broken_glass_01", office, "Auditor’s desk",
             "Glass scattered beneath the chair corroborates a disturbance.", e5, [s3]),
    ]
    facts = []
    def fact(n, statement, source, source_id, event, people, disclosure):
        facts.append(CanonicalFact(f[n], statement, source, source_id, [event], people, disclosure))

    public, interview, private = "case_file", "interrogation", "solution_only"
    fact(1, "The audit attributes missing receipts to the manager’s account.", "evidence", "clue_1", e1, [s1], public)
    fact(2, "Iris signed out the only gallery key before the duet.", "evidence", "clue_2", e2, [s1], public)
    fact(3, "Luc’s print is on the marked duet score.", "evidence", "clue_3", e3, [s2], public)
    fact(4, "The auditor’s cracked watch stopped at 20:05.", "evidence", "clue_4", e4, [], public)
    fact(5, "A broken tumbler lay beneath the overturned chair.", "evidence", "clue_5", e5, [], public)
    fact(6, "Iris collected the key in person.", "suspect", s1, e2, [s1], interview)
    fact(7, "Luc saw Iris leave the wings for the gallery before his entrance.", "suspect", s2, e2, [s1,s2], interview)
    fact(8, "Luc watched Noël play throughout the duet from 20:00 to 20:10.", "suspect", s2, e3, [s3], interview)
    fact(9, "Noël saw Luc singing continuously from 20:00 to 20:10.", "suspect", s3, e3, [s2], interview)
    fact(10, "The auditor had demanded payment of Luc’s overdue fee.", "victim", "victim", e1, [s2], public)
    fact(11, "Noël raised the alarm after the final bow.", "timeline", e5, e5, [s3], public)
    fact(12, "Iris pushed the auditor when he refused to withdraw the report.", "suspect", s1, e4, [s1], private)
    # The enclosed report also records the debt, so the red herring has a public route.
    evidence[0].disclosed_fact_ids.append(f[10])
    return CanonicalMystery(
        "The Gallery Duet", Crime(1946, "Theatre", office, s1, "Concealment of fraud",
        "Fatal fall during a confrontation", death, "Iris left the wings, confronted the auditor and returned the key.", death_event_id=e4),
        Victim("André Marchand", 58, "male", "Auditor", "Examined the theatre accounts.",
               "Sealed his findings.", "Pressed Luc for a fee.", "Had arranged a private meeting with Iris."),
        suspects, timeline, evidence, facts,
        [RedHerring("red_herring_001", s2, "Luc owed the auditor money.", "Luc was singing at the time of death.",
                    [f[10]], [f[9], f[4]])],
        SolutionRequirements([f[1], f[2], f[4], f[7], f[8], f[9]], [f[3], f[5]],
                             {s2: [f[4], f[9]], s3: [f[4], f[8]]},
                             ["Date the fall from the damaged watch.", "Place both musicians on stage at that minute.",
                              "Trace the office key and challenge Iris’s account with Luc’s sighting.",
                              "Connect the meeting to the missing receipts."],
                             "The musicians account for one another. Iris left for the gallery with the key before the audit could be posted."),
        PublicFactDisclosure(introduction_fact_ids=[], crime_scene_fact_ids=[f[11]],
                             victim_background_fact_ids=[], suspect_disclosures={
                                 suspect.id: SuspectFactDisclosure([], [], []) for suspect in suspects
                             }),
    )
