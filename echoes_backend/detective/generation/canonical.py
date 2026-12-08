from dataclasses import dataclass, asdict
import json



# CANONICAL CRIME


@dataclass
class Crime:
    year: int
    geographical_setting: str
    location: str

    culprit_id: str
    motive: str
    method: str
    time_of_death: str
    actual_sequence: str



# CANONICAL VICTIM

@dataclass
class Victim:
    name: str
    age: int
    gender: str
    occupation: str

    background: str
    recent_activities: str
    personal_conflicts: str
    concealed_information: str



# CANONICAL SUSPECT


@dataclass
class Suspect:
    id: str
    name: str
    age: int
    gender: str
    occupation: str
    image_id: str

    background: str
    relationship_to_victim: str
    recent_activities: str
    personal_conflicts: str

    claimed_alibi: str
    actual_whereabouts: str

    concealed_information: str
    knowledge_fact_ids: list[str]



# CANONICAL TIMELINE


@dataclass
class TimelineEvent:
    id: str
    time: str
    location: str
    description: str

    participant_ids: list[str]
    witness_ids: list[str]
    related_fact_ids: list[str]



# CANONICAL EVIDENCE


@dataclass
class Evidence:
    id: str
    name: str
    image_id: str

    location: str
    physical_description: str

    origin: str
    actual_significance: str

    related_event_ids: list[str]
    related_suspect_ids: list[str]
    disclosed_fact_ids: list[str]



# CANONICAL FACT


@dataclass
class CanonicalFact:
    id: str
    statement: str

    source_type: str
    source_id: str

    related_event_ids: list[str]
    related_suspect_ids: list[str]

    disclosure_stage: str



# RED HERRING


@dataclass
class RedHerring:
    id: str
    suspect_id: str

    suspicious_circumstance: str
    innocent_explanation: str

    misleading_fact_ids: list[str]
    resolving_fact_ids: list[str]



# SOLUTION REQUIREMENTS


@dataclass
class SolutionRequirements:
    required_fact_ids: list[str]
    supporting_fact_ids: list[str]

    suspect_exclusion_facts: dict[str, list[str]]

    reasoning_chain: list[str]
    explanation: str



# COMPLETE CANONICAL MYSTERY


@dataclass
class CanonicalMystery:
    title: str

    crime: Crime
    victim: Victim

    suspects: list[Suspect]
    timeline: list[TimelineEvent]
    evidence: list[Evidence]
    facts: list[CanonicalFact]
    red_herrings: list[RedHerring]

    solution_requirements: SolutionRequirements

    
    # SERIALIZATION
    

    def to_dict(self) -> dict:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(
            self.to_dict(),
            indent=2,
            ensure_ascii=False
        )

    
    # DESERIALIZATION
    
    @classmethod
    def from_dict(cls, data: dict):
        return cls(
            title=data["title"],

            crime=Crime(**data["crime"]),

            victim=Victim(**data["victim"]),

            suspects=[
                Suspect(**suspect)
                for suspect in data["suspects"]
            ],

            timeline=[
                TimelineEvent(**event)
                for event in data["timeline"]
            ],

            evidence=[
                Evidence(**item)
                for item in data["evidence"]
            ],

            facts=[
                CanonicalFact(**fact)
                for fact in data["facts"]
            ],

            red_herrings=[
                RedHerring(**red_herring)
                for red_herring in data["red_herrings"]
            ],

            solution_requirements=SolutionRequirements(
                **data["solution_requirements"]
            )
        )

    @classmethod
    def from_json(cls, json_data: str):
        data = json.loads(json_data)
        return cls.from_dict(data)